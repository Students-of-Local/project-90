#!/usr/bin/env python3
"""Deterministic renderer for ops-hobby-geocache-coord-offset."""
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

    def fn_render_geo_off(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lat_s = u.str_id(d["base_lat"], 20)
        lon_s = u.str_id(d["base_lon"], 20)
        br = u.int_in(d["bearing_deg"], 0, 359)
        dm = u.int_in(d["dist_m"], 1, 100000)
        if None in (lat_s, lon_s, br, dm):
            return u.inv(tid, "bad_input")
        def _dec(s, lim):
            neg = s.startswith("-")
            body = s[1:] if neg else s
            if not body or body.count(".") > 1:
                return None
            parts = body.split(".")
            if not u.digits(parts[0]) or (len(parts) == 2 and (not u.digits(parts[1]) or len(parts[1]) > 6)):
                return None
            frac = (parts[1] + "000000")[:6] if len(parts) == 2 else "000000"
            micro = int(parts[0]) * 1000000 + int(frac)
            val = -micro if neg else micro
            return val / 1000000.0 if -lim * 1000000 <= val <= lim * 1000000 else None
        lat1_deg = _dec(lat_s, 89)
        lon1_deg = _dec(lon_s, 180)
        if lat1_deg is None or lon1_deg is None:
            return u.inv(tid, "bad_coord")
        a = 6378137.0
        f = 1.0 / 298.257223563
        b = a * (1.0 - f)
        phi1 = math.radians(lat1_deg)
        lam1 = math.radians(lon1_deg)
        alp1 = math.radians(float(br))
        s = float(dm)
        sin_a1 = math.sin(alp1)
        cos_a1 = math.cos(alp1)
        tan_u1 = (1.0 - f) * math.tan(phi1)
        cos_u1 = 1.0 / math.sqrt(1.0 + tan_u1 * tan_u1)
        sin_u1 = tan_u1 * cos_u1
        sig1 = math.atan2(tan_u1, cos_a1)
        sin_a = cos_u1 * sin_a1
        cos2_a = 1.0 - sin_a * sin_a
        u2 = cos2_a * (a * a - b * b) / (b * b)
        A = 1.0 + u2 / 16384.0 * (4096.0 + u2 * (-768.0 + u2 * (320.0 - 175.0 * u2)))
        B = u2 / 1024.0 * (256.0 + u2 * (-128.0 + u2 * (74.0 - 47.0 * u2)))
        sig = s / (b * A)
        for _ in range(20):
            cos_2sm = math.cos(2.0 * sig1 + sig)
            sin_sig = math.sin(sig)
            cos_sig = math.cos(sig)
            dsig = B * sin_sig * (
                cos_2sm
                + B / 4.0 * (
                    cos_sig * (-1.0 + 2.0 * cos_2sm * cos_2sm)
                    - B / 6.0 * cos_2sm * (-3.0 + 4.0 * sin_sig * sin_sig) * (-3.0 + 4.0 * cos_2sm * cos_2sm)
                )
            )
            nxt = s / (b * A) + dsig
            if abs(nxt - sig) < 1e-12:
                sig = nxt
                break
            sig = nxt
        sin_sig = math.sin(sig)
        cos_sig = math.cos(sig)
        cos_2sm = math.cos(2.0 * sig1 + sig)
        tmp = sin_u1 * sin_sig - cos_u1 * cos_sig * cos_a1
        phi2 = math.atan2(sin_u1 * cos_sig + cos_u1 * sin_sig * cos_a1, (1.0 - f) * math.sqrt(sin_a * sin_a + tmp * tmp))
        lam = math.atan2(sin_sig * sin_a1, cos_u1 * cos_sig - sin_u1 * sin_sig * cos_a1)
        C = f / 16.0 * cos2_a * (4.0 + f * (4.0 - 3.0 * cos2_a))
        L = lam - (1.0 - C) * f * sin_a * (sig + C * sin_sig * (cos_2sm + C * cos_sig * (-1.0 + 2.0 * cos_2sm * cos_2sm)))
        lam2 = lam1 + L
        alp2 = math.atan2(sin_a, -tmp)
        lat2_m = int(round(math.degrees(phi2) * 1000000.0))
        lon2_d = math.degrees(lam2)
        while lon2_d > 180.0:
            lon2_d -= 360.0
        while lon2_d <= -180.0:
            lon2_d += 360.0
        lon2_m = int(round(lon2_d * 1000000.0))
        if lon2_m == -180000000:
            lon2_m = 180000000
        def _fmt(m):
            sg = "-" if m < 0 else ""
            am = abs(m)
            return f"{sg}{am // 1000000}.{am % 1000000:06d}"
        fb = int(round(math.degrees(alp2))) % 360
        quads = ("NE", "SE", "SW", "NW")
        return {
            "task_id": tid,
            "status": "valid",
            "dest_lat": _fmt(lat2_m),
            "dest_lon": _fmt(lon2_m),
            "final_bearing_deg": fb,
            "quadrant": quads[br // 90],
            "within_mile": dm <= 1609,
        }

    def fn_render_gtr_capo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cp = u.int_in(d["concert_pc"], 0, 11)
        cf = u.int_in(d["capo_fret"], 1, 9)
        cn = u.int_in(d["chords_n"], 1, 500)
        if None in (cp, cf, cn):
            return u.inv(tid, "bad_input")
        shape_pc = (cp - cf) % 12
        caged_open = shape_pc in (0, 2, 4, 7, 9)
        return {
            "task_id": tid,
            "status": "valid",
            "shape_pc": shape_pc,
            "is_open_key": caged_open,
            "chords_mapped": cn,
        }

    def fn_render_gtr_tens(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sm = u.int_in(d["scale_mm"], 500, 900)
        gm = u.int_in(d["gauge_mil"], 7, 135)
        hz = u.int_in(d["freq_hz"], 30, 500)
        if None in (sm, gm, hz):
            return u.inv(tid, "bad_input")
        tens_lb10 = u.div_he(sm * gm * hz, 100000)
        return {
            "task_id": tid,
            "status": "valid",
            "tension_index": tens_lb10,
            "neck_safe": 80 <= tens_lb10 <= 250,
        }

    def fn_render_ham_wspr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dk = u.int_in(d["dist_km"], 1, 20050)
        mw = u.int_in(d["tx_mw"], 1, 5000)
        sn = u.int_in(d["snr_db"], -34, 20)
        if None in (dk, mw, sn):
            return u.inv(tid, "bad_input")
        km_per_w = u.div_he(dk * 1000, mw)
        dx_spot = dk >= 3000 and sn >= -28
        return {
            "task_id": tid,
            "status": "valid",
            "km_per_watt": km_per_w,
            "dx_decode": dx_spot,
        }

    def fn_render_lpress_pt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bp = u.int_in(d["body_pt"], 6, 72)
        lp = u.int_in(d["lead_pt"], 0, 24)
        ln = u.int_in(d["lines_n"], 1, 200)
        if None in (bp, lp, ln):
            return u.inv(tid, "bad_input")
        tot_pt = (bp + lp) * ln
        picas, rem_pt = divmod(tot_pt, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "total_points": tot_pt,
            "depth_picas": picas,
            "rem_points": rem_pt,
        }

    RENDER_FNS = {
        "ops-hobby-geocache-coord-offset": fn_render_geo_off,
        "ops-hobby-guitar-capo-voicing": fn_render_gtr_capo,
        "ops-hobby-guitar-string-tension": fn_render_gtr_tens,
        "ops-hobby-ham-wspr-grid-dist": fn_render_ham_wspr,
        "ops-hobby-letterpress-leading-pt": fn_render_lpress_pt,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "mead_tosna": "ops-hobby-mead-staggered-nutrient",
        "midi_tempo": "ops-hobby-midi-tempo-track-map",
        "rail_scale": "ops-hobby-model-railroad-scale",
        "morse_cw": "ops-hobby-morse-cw-farnsworth",
        "mxml_beat": "ops-hobby-musicxml-measure-beats",
    }

    def fn_render_mead_tosna(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lt = u.int_in(d["liters"], 1, 500)
        og = u.int_in(d["og_pts"], 40, 200)
        yf = u.int_in(d["yan_fac"], 75, 125)
        if None in (lt, og, yf):
            return u.inv(tid, "bad_input")
        tot_dg = u.div_he(lt * og * yf, 2500)
        per_add_dg = u.div_he(tot_dg, 4)
        return {
            "task_id": tid,
            "status": "valid",
            "total_fermaido_dg": tot_dg,
            "per_step_dg": per_add_dg,
            "high_gravity": og >= 110,
        }

    def fn_render_midi_tempo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tk = u.int_in(d["ticks"], 0, 10000000)
        pq = u.int_in(d["ppq"], 24, 9600)
        bp = u.int_in(d["bpm"], 20, 300)
        if None in (tk, pq, bp):
            return u.inv(tid, "bad_input")
        beats = tk // pq
        bar_idx = (beats // 4) + 1
        ms = u.div_he(tk * 60000, pq * bp)
        return {
            "task_id": tid,
            "status": "valid",
            "bar_num": bar_idx,
            "elapsed_ms": ms,
        }

    def fn_render_rail_scale(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pm = u.int_in(d["proto_mm"], 100, 1000000)
        sd = u.int_in(d["scale_den"], 20, 250)
        cm = u.int_in(d["clr_mm"], 1, 500)
        if None in (pm, sd, cm):
            return u.inv(tid, "bad_input")
        model_mm = u.div_he(pm, sd)
        clears = model_mm <= cm
        return {
            "task_id": tid,
            "status": "valid",
            "model_mm": model_mm,
            "margin_mm": cm - model_mm,
            "clearance_ok": clears,
        }

    def fn_render_morse_cw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cw = u.int_in(d["char_wpm"], 5, 60)
        ew = u.int_in(d["eff_wpm"], 3, 60)
        wn = u.int_in(d["words_n"], 1, 500)
        if None in (cw, ew, wn) or ew > cw:
            return u.inv(tid, "bad_input")
        dit_ms = u.div_he(1200, cw)
        dah_ms = dit_ms * 3
        dur_sec = u.div_he(wn * 60, ew)
        return {
            "task_id": tid,
            "status": "valid",
            "dit_ms": dit_ms,
            "dah_ms": dah_ms,
            "tx_sec": dur_sec,
        }

    def fn_render_mxml_beat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["score_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        segs = [p.strip() for p in s.split(";") if p.strip()]
        if len(segs) < 2 or not segs[0].startswith("time=") or "/" not in segs[0]:
            return u.inv(tid, "bad_input")
        ts = segs[0][5:].strip()
        tparts = ts.split("/")
        if len(tparts) != 2:
            return u.inv(tid, "bad_input")
        num = u.csv_int(tparts[0].strip(), 1, 12)
        den = u.csv_int(tparts[1].strip(), 2, 8)
        if num is None or den not in (2, 4, 8):
            return u.inv(tid, "bad_input")
        target_units = num * (8 // den)
        bad_beats = []
        miss_bars = []
        for idx, seg in enumerate(segs[1:], 1):
            if "=" not in seg or "|" not in seg:
                return u.inv(tid, "bad_input")
            lhs, rhs = seg.split("=", 1)
            lhs = lhs.strip()
            if lhs != "m" + str(idx):
                return u.inv(tid, "bad_input")
            rparts = [x.strip() for x in rhs.split("|")]
            if len(rparts) != 2 or rparts[1] not in ("bar", "none"):
                return u.inv(tid, "bad_input")
            durs = [x.strip() for x in rparts[0].split(",") if x.strip()]
            if not durs:
                return u.inv(tid, "bad_input")
            total = 0
            for dt in durs:
                dv = u.csv_int(dt, 1, 32)
                if dv is None:
                    return u.inv(tid, "bad_input")
                total += dv
            if total != target_units:
                bad_beats.append(idx)
            if rparts[1] == "none":
                miss_bars.append(idx)
        return {
            "task_id": tid,
            "status": "valid",
            "measure_count": len(segs) - 1,
            "target_units": target_units,
            "bad_beat_measures": bad_beats,
            "missing_barlines": miss_bars,
            "score_valid": len(bad_beats) == 0 and len(miss_bars) == 0,
        }

    RENDER_FNS = {
        "ops-hobby-mead-staggered-nutrient": fn_render_mead_tosna,
        "ops-hobby-midi-tempo-track-map": fn_render_midi_tempo,
        "ops-hobby-model-railroad-scale": fn_render_rail_scale,
        "ops-hobby-morse-cw-farnsworth": fn_render_morse_cw,
        "ops-hobby-musicxml-measure-beats": fn_render_mxml_beat,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "nash_num": "ops-hobby-nashville-number-chart",
        "orig_grid": "ops-hobby-origami-paper-grid-fit",
        "piano_inv": "ops-hobby-piano-chord-inversion",
        "piano_tun": "ops-hobby-piano-tuning-inharmonic",
        "pizza_dgh": "ops-hobby-pizza-dough-ball-scale",
    }

    def fn_render_nash_num(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        kp = u.int_in(d["key_pc"], 0, 11)
        cp = u.int_in(d["chord_pc"], 0, 11)
        bn = u.int_in(d["bars_n"], 1, 500)
        if None in (kp, cp, bn):
            return u.inv(tid, "bad_input")
        semi = (cp - kp) % 12
        deg_map = {0: 1, 2: 2, 4: 3, 5: 4, 7: 5, 9: 6, 11: 7}
        diatonic = semi in deg_map
        degree = deg_map.get(semi, 0)
        return {
            "task_id": tid,
            "status": "valid",
            "semitone_off": semi,
            "scale_degree": degree,
            "is_diatonic": diatonic,
        }

    def fn_render_orig_grid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gd = u.int_in(d["grid_divs"], 4, 128)
        fm = u.int_in(d["final_mm"], 20, 1000)
        sf = u.int_in(d["scale_fac"], 2, 10)
        if None in (gd, fm, sf):
            return u.inv(tid, "bad_input")
        sq_mm = fm * sf
        unit_mm10 = u.div_he(sq_mm * 10, gd)
        return {
            "task_id": tid,
            "status": "valid",
            "start_square_mm": sq_mm,
            "grid_unit_mm10": unit_mm10,
            "foldable_unit": unit_mm10 >= 40,
        }

    def fn_render_piano_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rm = u.int_in(d["root_midi"], 21, 96)
        iv = u.int_in(d["inv_idx"], 0, 3)
        ct = u.int_in(d["chord_tones"], 3, 4)
        if None in (rm, iv, ct) or iv >= ct:
            return u.inv(tid, "bad_input")
        offs = (0, 4, 7) if ct == 3 else (0, 4, 7, 11)
        bass = rm + offs[iv]
        top = rm + offs[iv - 1] + 12 if iv > 0 else rm + offs[-1]
        return {
            "task_id": tid,
            "status": "valid",
            "bass_midi": bass,
            "top_midi": top,
            "span_semitones": top - bass,
        }

    def fn_render_piano_tun(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ki = u.int_in(d["key_idx"], 1, 88)
        bp = u.int_in(d["b_ppm"], 1, 5000)
        pn = u.int_in(d["partial_n"], 2, 8)
        if None in (ki, bp, pn):
            return u.inv(tid, "bad_input")
        stretch_c10 = u.div_he(bp * pn * pn * 8686, 1000000)
        return {
            "task_id": tid,
            "status": "valid",
            "stretch_cents10": stretch_c10,
            "treble_zone": ki >= 60,
        }

    def fn_render_pizza_dgh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bl = u.int_in(d["balls"], 1, 200)
        bg = u.int_in(d["ball_g"], 100, 600)
        hp = u.int_in(d["hydr_pct"], 50, 85)
        if None in (bl, bg, hp):
            return u.inv(tid, "bad_input")
        tot_g = bl * bg
        flour_g = u.div_he(tot_g * 100, 103 + hp)
        water_g = u.div_he(flour_g * hp, 100)
        salt_g = u.div_he(flour_g * 3, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "total_dough_g": tot_g,
            "flour_g": flour_g,
            "water_g": water_g,
            "salt_g": salt_g,
        }

    RENDER_FNS = {
        "ops-hobby-nashville-number-chart": fn_render_nash_num,
        "ops-hobby-origami-paper-grid-fit": fn_render_orig_grid,
        "ops-hobby-piano-chord-inversion": fn_render_piano_inv,
        "ops-hobby-piano-tuning-inharmonic": fn_render_piano_tun,
        "ops-hobby-pizza-dough-ball-scale": fn_render_pizza_dgh,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "poly_sub": "ops-hobby-polyrhythm-subdivide",
        "rc_prop": "ops-hobby-rc-prop-pitch-speed",
        "roast_chk": "ops-hobby-roast-chicken-oven-time",
        "rkt_twr": "ops-hobby-rocket-thrust-to-weight",
        "scale_mod": "ops-hobby-scale-mode-intervals",
    }

    def fn_render_poly_sub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        va = u.int_in(d["voice_a"], 2, 16)
        vb = u.int_in(d["voice_b"], 2, 16)
        bp = u.int_in(d["bpm"], 30, 300)
        if None in (va, vb, bp):
            return u.inv(tid, "bad_input")
        x, y = va, vb
        while y:
            x, y = y, x % y
        lcm = (va * vb) // x
        sub_ms = u.div_he(60000, bp * (lcm // vb))
        return {
            "task_id": tid,
            "status": "valid",
            "grid_lcm": lcm,
            "subdiv_ms": sub_ms,
            "is_coprime": x == 1,
        }

    def fn_render_rc_prop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        kv = u.int_in(d["kv"], 100, 10000)
        cs = u.int_in(d["cells_s"], 1, 12)
        pi = u.int_in(d["pitch_in"], 2, 24)
        if None in (kv, cs, pi):
            return u.inv(tid, "bad_input")
        rpm = u.div_he(kv * cs * 37, 10)
        pitch_mph = u.div_he(rpm * pi, 1056)
        return {
            "task_id": tid,
            "status": "valid",
            "loaded_rpm": rpm,
            "pitch_mph": pitch_mph,
        }

    def fn_render_roast_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        wo = u.int_in(d["wt_oz"], 32, 320)
        mp = u.int_in(d["min_per_lb"], 12, 30)
        rm = u.int_in(d["rest_min"], 5, 45)
        if None in (wo, mp, rm):
            return u.inv(tid, "bad_input")
        cook_min = u.div_he(wo * mp, 16)
        tot_min = cook_min + rm
        return {
            "task_id": tid,
            "status": "valid",
            "roast_min": cook_min,
            "total_prep_min": tot_min,
        }

    def fn_render_rkt_twr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mg = u.int_in(d["mass_g"], 20, 10000)
        an = u.int_in(d["avg_n10"], 10, 5000)
        rc = u.int_in(d["rod_cm"], 60, 300)
        if None in (mg, an, rc):
            return u.inv(tid, "bad_input")
        twr_x10 = u.div_he(an * 1000, mg * 98)
        return {
            "task_id": tid,
            "status": "valid",
            "twr_x10": twr_x10,
            "flight_safe": twr_x10 >= 50 and rc >= 90,
        }

    def fn_render_scale_mod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rp = u.int_in(d["root_pc"], 0, 11)
        mi = u.int_in(d["mode_id"], 1, 7)
        oc = u.int_in(d["octaves"], 1, 4)
        if None in (rp, mi, oc):
            return u.inv(tid, "bad_input")
        rel_maj_off = (0, 2, 4, 5, 7, 9, 11)[mi - 1]
        parent_pc = (rp - rel_maj_off) % 12
        note_count = 7 * oc + 1
        return {
            "task_id": tid,
            "status": "valid",
            "parent_major_pc": parent_pc,
            "total_notes": note_count,
        }

    RENDER_FNS = {
        "ops-hobby-polyrhythm-subdivide": fn_render_poly_sub,
        "ops-hobby-rc-prop-pitch-speed": fn_render_rc_prop,
        "ops-hobby-roast-chicken-oven-time": fn_render_roast_chk,
        "ops-hobby-rocket-thrust-to-weight": fn_render_rkt_twr,
        "ops-hobby-scale-mode-intervals": fn_render_scale_mod,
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
