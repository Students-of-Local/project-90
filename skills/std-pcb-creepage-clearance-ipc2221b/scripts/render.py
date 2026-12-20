#!/usr/bin/env python3
"""Deterministic renderer for std-pcb-creepage-clearance-ipc2221b."""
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
  "std-pcb-creepage-clearance-ipc2221b": "std-pcb-creepage-clearance-ipc2221b",
  "std-pharmacokinetic-auc-half-life": "std-pharmacokinetic-auc-half-life",
  "std-plus-code-olc-codec": "std-plus-code-olc-codec",
  "std-point-in-polygon-winding": "std-point-in-polygon-winding",
  "std-polygon-shoelace-spherical-area": "std-polygon-shoelace-spherical-area",
  "std-power-factor-capacitor-kvar": "std-power-factor-capacitor-kvar",
  "std-protein-mw-pi-extinction": "std-protein-mw-pi-extinction",
  "std-recipe-usda-nutrition-panel": "std-recipe-usda-nutrition-panel",
  "std-seismic-magnitude-energy-moment": "std-seismic-magnitude-energy-moment",
  "std-sequence-gc-cpg-kmer-profile": "std-sequence-gc-cpg-kmer-profile",
  "std-si-unit-conversion-exact": "std-si-unit-conversion-exact",
  "std-signal-fft-bin-nyquist-calc": "std-signal-fft-bin-nyquist-calc",
  "std-smiles-formula-check": "std-smiles-formula-check",
  "std-soil-uscs-usda-texture-class": "std-soil-uscs-usda-texture-class",
  "std-solar-lunar-ephemeris-phase": "std-solar-lunar-ephemeris-phase",
  "std-solar-pv-azimuth-tilt-irrad": "std-solar-pv-azimuth-tilt-irrad",
  "std-spc-xbar-r-cpk-process-cap": "std-spc-xbar-r-cpk-process-cap",
  "std-spring-helical-rate-stress": "std-spring-helical-rate-stress",
  "std-steam-iapws-saturation-table": "std-steam-iapws-saturation-table",
  "std-sun-earth-ecef-lla-convert": "std-sun-earth-ecef-lla-convert"
}
REQ_FIELDS = {
  "std-pcb-creepage-clearance-ipc2221b": [
    "v_peak",
    "coated",
    "internal"
  ],
  "std-pharmacokinetic-auc-half-life": [
    "c1",
    "c2",
    "dt_hr",
    "ke_e4"
  ],
  "std-plus-code-olc-codec": [
    "code"
  ],
  "std-point-in-polygon-winding": [
    "query_pt",
    "poly_spec"
  ],
  "std-polygon-shoelace-spherical-area": [
    "geom_spec"
  ],
  "std-power-factor-capacitor-kvar": [
    "kw",
    "pf1_bps",
    "pf2_bps"
  ],
  "std-protein-mw-pi-extinction": [
    "seq"
  ],
  "std-recipe-usda-nutrition-panel": [
    "grams",
    "cal_100g",
    "servings"
  ],
  "std-seismic-magnitude-energy-moment": [
    "mw_x10"
  ],
  "std-sequence-gc-cpg-kmer-profile": [
    "dna"
  ],
  "std-si-unit-conversion-exact": [
    "kind",
    "val_x100"
  ],
  "std-signal-fft-bin-nyquist-calc": [
    "fs_hz",
    "n_fft"
  ],
  "std-smiles-formula-check": [
    "smiles"
  ],
  "std-soil-uscs-usda-texture-class": [
    "sand_pct",
    "silt_pct",
    "clay_pct"
  ],
  "std-solar-lunar-ephemeris-phase": [
    "year",
    "month",
    "day"
  ],
  "std-solar-pv-azimuth-tilt-irrad": [
    "dni",
    "inc_deg",
    "dhi",
    "tilt_deg"
  ],
  "std-spc-xbar-r-cpk-process-cap": [
    "mean_x10",
    "sigma_x10",
    "lsl_x10",
    "usl_x10"
  ],
  "std-spring-helical-rate-stress": [
    "wire_mm",
    "mean_mm",
    "coils",
    "g_gpa"
  ],
  "std-steam-iapws-saturation-table": [
    "temp_c"
  ],
  "std-sun-earth-ecef-lla-convert": [
    "mode",
    "coord_spec"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "std-pcb-creepage-clearance-ipc2221b": [
    "coated",
    "internal",
    "v_peak"
  ],
  "std-pharmacokinetic-auc-half-life": [
    "c1",
    "c2",
    "dt_hr",
    "ke_e4"
  ],
  "std-plus-code-olc-codec": [
    "code"
  ],
  "std-point-in-polygon-winding": [
    "poly_spec",
    "query_pt"
  ],
  "std-polygon-shoelace-spherical-area": [
    "geom_spec"
  ],
  "std-power-factor-capacitor-kvar": [
    "kw",
    "pf1_bps",
    "pf2_bps"
  ],
  "std-protein-mw-pi-extinction": [
    "seq"
  ],
  "std-recipe-usda-nutrition-panel": [
    "cal_100g",
    "grams",
    "servings"
  ],
  "std-seismic-magnitude-energy-moment": [
    "mw_x10"
  ],
  "std-sequence-gc-cpg-kmer-profile": [
    "dna"
  ],
  "std-si-unit-conversion-exact": [
    "kind",
    "val_x100"
  ],
  "std-signal-fft-bin-nyquist-calc": [
    "fs_hz",
    "n_fft"
  ],
  "std-smiles-formula-check": [
    "smiles"
  ],
  "std-soil-uscs-usda-texture-class": [
    "clay_pct",
    "sand_pct",
    "silt_pct"
  ],
  "std-solar-lunar-ephemeris-phase": [
    "day",
    "month",
    "year"
  ],
  "std-solar-pv-azimuth-tilt-irrad": [
    "dhi",
    "dni",
    "inc_deg",
    "tilt_deg"
  ],
  "std-spc-xbar-r-cpk-process-cap": [
    "lsl_x10",
    "mean_x10",
    "sigma_x10",
    "usl_x10"
  ],
  "std-spring-helical-rate-stress": [
    "coils",
    "g_gpa",
    "mean_mm",
    "wire_mm"
  ],
  "std-steam-iapws-saturation-table": [
    "temp_c"
  ],
  "std-sun-earth-ecef-lla-convert": [
    "coord_spec",
    "mode"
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
        "pcb_clr": "std-pcb-creepage-clearance-ipc2221b",
        "pk_auc": "std-pharmacokinetic-auc-half-life",
        "olc_cod": "std-plus-code-olc-codec",
        "pip_wnd": "std-point-in-polygon-winding",
        "poly_ar": "std-polygon-shoelace-spherical-area",
    }

    def fn_render_pcb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vp = u.int_in(d["v_peak"], 1, 5000)
        ct = d["coated"]
        it = d["internal"]
        if vp is None or type(ct) is not bool or type(it) is not bool:
            return u.inv(tid, "bad_input")
        # IPC-2221B simplified clearance in micrometers
        if vp <= 50:
            base = 100 if it else (130 if ct else 600)
        elif vp <= 150:
            base = 200 if it else (400 if ct else 600)
        elif vp <= 300:
            base = 200 if it else (400 if ct else 1250)
        elif vp <= 500:
            base = 250 if it else (800 if ct else 2500)
        else:
            base = (250 if it else (800 if ct else 2500)) + (vp - 500) * (3 if (it or ct) else 5)
        return {
            "task_id": tid,
            "status": "valid",
            "clear_um": base,
            "high_volt": vp > 300,
        }

    def fn_render_pk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        c1 = u.int_in(d["c1"], 1, 100000)
        c2 = u.int_in(d["c2"], 1, 100000)
        dt = u.int_in(d["dt_hr"], 1, 240)
        ke = u.int_in(d["ke_e4"], 10, 50000)
        if None in (c1, c2, dt, ke):
            return u.inv(tid, "bad_input")
        auc_seg = u.div_he((c1 + c2) * dt, 2)
        auc_tail = u.div_he(c2 * 10000, ke)
        t_half_x10 = int(round(math.log(2.0) / (ke / 10000.0) * 10.0))
        return {
            "task_id": tid,
            "status": "valid",
            "auc_seg": auc_seg,
            "auc_inf": auc_seg + auc_tail,
            "t_half_x10": t_half_x10,
        }

    def fn_render_olc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cd = d["code"]
        alpha = "23456789CFGHJMPQRVWX"
        if not isinstance(cd, str) or len(cd) != 9 or cd[8] != "+":
            return u.inv(tid, "bad_input")
        body = cd[:8]
        if any(ch not in alpha for ch in body):
            return u.inv(tid, "bad_input")
        lat_e4 = -900000
        lon_e4 = -1800000
        w_e4 = (200000, 10000, 500, 25)
        for k in range(4):
            lat_e4 += alpha.index(body[2 * k]) * w_e4[k]
            lon_e4 += alpha.index(body[2 * k + 1]) * w_e4[k]
        return {
            "task_id": tid,
            "status": "valid",
            "lat_e3": u.div_he(lat_e4, 10),
            "lon_e3": u.div_he(lon_e4, 10),
        }

    def fn_render_pip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qraw = u.str_id(d["query_pt"], 40)
        praw = u.str_id(d["poly_spec"], 210)
        if qraw is None or praw is None:
            return u.inv(tid, "bad_input")

        def _dec_e4(tok):
            s = tok.strip()
            if not s:
                return None
            neg = s[0] == "-"
            if neg or s[0] == "+":
                s = s[1:]
            if not s:
                return None
            if "." in s:
                a, b = s.split(".", 1)
                if not (u.digits(a) and u.digits(b)) or len(b) > 4:
                    return None
                val = int(a) * 10000 + int(b.ljust(4, "0"))
            else:
                if not u.digits(s):
                    return None
                val = int(s) * 10000
            return -val if neg else val

        def _parse_pt(s):
            parts = s.split(",")
            if len(parts) != 2:
                return None
            xv, yv = _dec_e4(parts[0]), _dec_e4(parts[1])
            if xv is None or yv is None or abs(xv) > 1800000 or abs(yv) > 900000:
                return None
            return (xv, yv)

        qpt = _parse_pt(qraw)
        if qpt is None:
            return u.inv(tid, "bad_coord")
        outer = None
        holes = []
        for seg in praw.split("|"):
            if "=" not in seg:
                return u.inv(tid, "bad_poly")
            k, v = seg.split("=", 1)
            pts = [_parse_pt(p) for p in v.split(";")]
            if any(p is None for p in pts) or len(pts) < 4 or pts[0] != pts[-1]:
                return u.inv(tid, "bad_poly")
            if k == "ext":
                if outer is not None:
                    return u.inv(tid, "bad_poly")
                outer = pts
            elif k == "hole":
                holes.append(pts)
            else:
                return u.inv(tid, "bad_poly")
        if outer is None:
            return u.inv(tid, "bad_poly")

        def _wn_ring(pt, ring):
            px, py = pt
            wn = 0
            on_e = False
            for i in range(len(ring) - 1):
                x1, y1 = ring[i]
                x2, y2 = ring[i + 1]
                cross = (x2 - x1) * (py - y1) - (px - x1) * (y2 - y1)
                if cross == 0 and min(x1, x2) <= px <= max(x1, x2) and min(y1, y2) <= py <= max(y1, y2):
                    on_e = True
                if y1 <= py:
                    if y2 > py and cross > 0:
                        wn += 1
                else:
                    if y2 <= py and cross < 0:
                        wn -= 1
            return wn, on_e

        own, oedge = _wn_ring(qpt, outer)
        in_outer = (own != 0) or oedge
        in_hole = False
        hedge = False
        for h in holes:
            hwn, he = _wn_ring(qpt, h)
            if he:
                hedge = True
            elif hwn != 0:
                in_hole = True
        on_bnd = oedge or hedge
        out = {
            "task_id": tid,
            "status": "valid",
            "outer_winding": own,
            "in_outer": in_outer,
            "in_hole": in_hole,
            "on_boundary": on_bnd,
            "contained": in_outer and not in_hole,
        }
        return out

    def fn_render_poly(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["geom_spec"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _dec_e4(tok):
            s = tok.strip()
            if not s:
                return None
            neg = s[0] == "-"
            if neg or s[0] == "+":
                s = s[1:]
            if not s:
                return None
            if "." in s:
                a, b = s.split(".", 1)
                if not (u.digits(a) and u.digits(b)) or len(b) > 4:
                    return None
                val = int(a) * 10000 + int(b.ljust(4, "0"))
            else:
                if not u.digits(s):
                    return None
                val = int(s) * 10000
            return -val if neg else val

        def _ring_areas(pts):
            s2 = 0
            sph = 0.0
            for i in range(len(pts) - 1):
                x1, y1 = pts[i]
                x2, y2 = pts[i + 1]
                s2 += x1 * y2 - x2 * y1
                lam1 = math.radians(x1 / 10000.0)
                lam2 = math.radians(x2 / 10000.0)
                phi1 = math.radians(y1 / 10000.0)
                phi2 = math.radians(y2 / 10000.0)
                sph += (lam2 - lam1) * (2.0 + math.sin(phi1) + math.sin(phi2))
            r_km = 6371.0072
            geo_km2 = abs(sph) * (r_km * r_km / 2.0)
            return abs(s2), geo_km2

        polys = [p.strip() for p in raw.split("||")]
        if not polys or any(not p for p in polys):
            return u.inv(tid, "bad_geom")
        tot_planar_2e8 = 0
        tot_geo = 0.0
        hcnt = 0
        for poly in polys:
            segs = poly.split("|")
            ext_a2 = None
            ext_geo = 0.0
            hole_a2 = 0
            hole_geo = 0.0
            for seg in segs:
                if "=" not in seg:
                    return u.inv(tid, "bad_geom")
                k, v = seg.split("=", 1)
                pts = []
                for pr in v.split(";"):
                    xy = pr.split(",")
                    if len(xy) != 2:
                        return u.inv(tid, "bad_geom")
                    xv, yv = _dec_e4(xy[0]), _dec_e4(xy[1])
                    if xv is None or yv is None or abs(xv) > 1800000 or abs(yv) > 900000:
                        return u.inv(tid, "bad_geom")
                    pts.append((xv, yv))
                if len(pts) < 4 or pts[0] != pts[-1]:
                    return u.inv(tid, "bad_geom")
                a2, gk = _ring_areas(pts)
                if k == "poly":
                    if ext_a2 is not None:
                        return u.inv(tid, "bad_geom")
                    ext_a2, ext_geo = a2, gk
                elif k == "hole":
                    hole_a2 += a2
                    hole_geo += gk
                    hcnt += 1
                else:
                    return u.inv(tid, "bad_geom")
            if ext_a2 is None or hole_a2 > ext_a2:
                return u.inv(tid, "bad_geom")
            tot_planar_2e8 += ext_a2 - hole_a2
            tot_geo += max(0.0, ext_geo - hole_geo)
        out = {
            "task_id": tid,
            "status": "valid",
            "polygon_count": len(polys),
            "hole_count": hcnt,
            "planar_deg2_e4": u.div_he(tot_planar_2e8, 20000),
            "geodesic_km2_x10": int(round(tot_geo * 10.0)),
        }
        return out

    RENDER_FNS = {
        "std-pcb-creepage-clearance-ipc2221b": fn_render_pcb,
        "std-pharmacokinetic-auc-half-life": fn_render_pk,
        "std-plus-code-olc-codec": fn_render_olc,
        "std-point-in-polygon-winding": fn_render_pip,
        "std-polygon-shoelace-spherical-area": fn_render_poly,
    }
    return RENDER_FNS


def _init_b1():
    import math

    ROUTES = {
        "pf_cap": "std-power-factor-capacitor-kvar",
        "prot_mw": "std-protein-mw-pi-extinction",
        "nut_dv": "std-recipe-usda-nutrition-panel",
        "seis_mw": "std-seismic-magnitude-energy-moment",
        "seq_gc": "std-sequence-gc-cpg-kmer-profile",
    }

    def fn_render_pf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kw = u.int_in(d["kw"], 1, 100000)
        p1 = u.int_in(d["pf1_bps"], 5000, 9999)
        p2 = u.int_in(d["pf2_bps"], 5000, 10000)
        if None in (kw, p1, p2) or p2 <= p1:
            return u.inv(tid, "bad_input")
        t1 = math.tan(math.acos(p1 / 10000.0))
        t2 = math.tan(math.acos(p2 / 10000.0))
        kvar = int(round(kw * (t1 - t2)))
        return {
            "task_id": tid,
            "status": "valid",
            "kvar_req": kvar,
            "kva_before": u.div_he(kw * 10000, p1),
            "kva_after": u.div_he(kw * 10000, p2),
        }

    def fn_render_prot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sq = d["seq"]
        aa_w = {
            "A": 71, "R": 156, "N": 114, "D": 115, "C": 103, "E": 129, "Q": 128, "G": 57,
            "H": 137, "I": 113, "L": 113, "K": 128, "M": 131, "F": 147, "P": 97, "S": 87,
            "T": 101, "W": 186, "Y": 163, "V": 99,
        }
        if not isinstance(sq, str) or not (1 <= len(sq) <= 200) or any(ch not in aa_w for ch in sq):
            return u.inv(tid, "bad_input")
        mw = 18 + sum(aa_w[ch] for ch in sq)
        eps = sq.count("W") * 5500 + sq.count("Y") * 1490 + (sq.count("C") // 2) * 125
        return {
            "task_id": tid,
            "status": "valid",
            "len_aa": len(sq),
            "mw_da": mw,
            "eps_a280": eps,
        }

    def fn_render_nut(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gm = u.int_in(d["grams"], 1, 50000)
        cl = u.int_in(d["cal_100g"], 0, 900)
        sv = u.int_in(d["servings"], 1, 100)
        if None in (gm, cl, sv):
            return u.inv(tid, "bad_input")
        tot_kcal = u.div_he(gm * cl, 100)
        per_srv = u.div_he(tot_kcal, sv)
        dv_pct = u.div_he(per_srv * 100, 2000)
        return {
            "task_id": tid,
            "status": "valid",
            "kcal_total": tot_kcal,
            "kcal_serving": per_srv,
            "dv_pct": dv_pct,
        }

    def fn_render_seis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mw10 = u.int_in(d["mw_x10"], 10, 95)
        if mw10 is None:
            return u.inv(tid, "bad_input")
        log10_m0_x10 = u.div_he(3 * mw10 + 182, 2)
        log10_e_x10 = u.div_he(3 * mw10 + 96, 2)
        cls = "major" if mw10 >= 70 else ("strong" if mw10 >= 60 else ("moderate" if mw10 >= 50 else "light"))
        return {
            "task_id": tid,
            "status": "valid",
            "log10_m0_x10": log10_m0_x10,
            "log10_e_x10": log10_e_x10,
            "quake_class": cls,
        }

    def fn_render_dna(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        seq = d["dna"]
        if not isinstance(seq, str) or not (2 <= len(seq) <= 200) or any(ch not in "ACGT" for ch in seq):
            return u.inv(tid, "bad_input")
        gc = seq.count("G") + seq.count("C")
        cpg = sum(1 for i in range(len(seq) - 1) if seq[i:i + 2] == "CG")
        return {
            "task_id": tid,
            "status": "valid",
            "len_bp": len(seq),
            "gc_bps": u.div_he(gc * 10000, len(seq)),
            "cpg_cnt": cpg,
        }

    RENDER_FNS = {
        "std-power-factor-capacitor-kvar": fn_render_pf,
        "std-protein-mw-pi-extinction": fn_render_prot,
        "std-recipe-usda-nutrition-panel": fn_render_nut,
        "std-seismic-magnitude-energy-moment": fn_render_seis,
        "std-sequence-gc-cpg-kmer-profile": fn_render_dna,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "si_conv": "std-si-unit-conversion-exact",
        "fft_bin": "std-signal-fft-bin-nyquist-calc",
        "smiles": "std-smiles-formula-check",
        "soil_cl": "std-soil-uscs-usda-texture-class",
        "ephem": "std-solar-lunar-ephemeris-phase",
    }

    def fn_render_si(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kd = d["kind"]
        v = u.int_in(d["val_x100"], 1, 10**7)
        factors = {"lb_to_g": (45359237, 100000), "psi_to_pa": (6894757, 1000), "btu_to_j": (1055056, 1000)}
        if not isinstance(kd, str) or kd not in factors or v is None:
            return u.inv(tid, "bad_input")
        num, den = factors[kd]
        out = u.div_he(v * num, den * 100)
        return {
            "task_id": tid,
            "status": "valid",
            "si_int": out,
            "kind": kd,
        }

    def fn_render_fft(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fs = u.int_in(d["fs_hz"], 100, 10**7)
        nf = u.int_in(d["n_fft"], 16, 65536)
        if None in (fs, nf) or (nf & (nf - 1)) != 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "nyquist_hz": fs // 2,
            "bin_mhz": u.div_he(fs * 1000, nf),
            "uniq_bins": nf // 2 + 1,
        }

    def fn_render_smi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = d["smiles"]
        allowed = "CNOSPFIBrcnosp()[]=#+-123456789"
        if not isinstance(sm, str) or not (1 <= len(sm) <= 100) or any(ch not in allowed for ch in sm):
            return u.inv(tid, "bad_input")
        depth = 0
        for ch in sm:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    break
        rings = {}
        for ch in sm:
            if "1" <= ch <= "9":
                rings[ch] = rings.get(ch, 0) + 1
        ring_ok = all(v % 2 == 0 for v in rings.values())
        c_cnt = sm.count("C") + sm.count("c")
        return {
            "task_id": tid,
            "status": "valid",
            "paren_ok": depth == 0,
            "ring_ok": ring_ok,
            "carbon_cnt": c_cnt,
        }

    def fn_render_soilc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["sand_pct"], 0, 100)
        sl = u.int_in(d["silt_pct"], 0, 100)
        cl = u.int_in(d["clay_pct"], 0, 100)
        if None in (sn, sl, cl) or sn + sl + cl != 100:
            return u.inv(tid, "bad_input")
        if cl >= 40:
            tex = "clay"
        elif sn >= 85:
            tex = "sand"
        elif sl >= 80:
            tex = "silt"
        elif cl >= 27:
            tex = "clay_loam"
        else:
            tex = "loam"
        return {
            "task_id": tid,
            "status": "valid",
            "fines_pct": sl + cl,
            "texture": tex,
        }

    def fn_render_eph(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        yr = u.int_in(d["year"], 1900, 2100)
        mo = u.int_in(d["month"], 1, 12)
        dy = u.int_in(d["day"], 1, 31)
        if None in (yr, mo, dy):
            return u.inv(tid, "bad_input")
        if mo in (4, 6, 9, 11) and dy > 30:
            return u.inv(tid, "bad_input")
        leap = (yr % 4 == 0 and yr % 100 != 0) or (yr % 400 == 0)
        if mo == 2 and dy > (29 if leap else 28):
            return u.inv(tid, "bad_input")
        a = (14 - mo) // 12
        y = yr + 4800 - a
        m = mo + 12 * a - 3
        jdn = dy + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
        return {
            "task_id": tid,
            "status": "valid",
            "jdn": jdn,
            "mjd": jdn - 2400001,
        }

    RENDER_FNS = {
        "std-si-unit-conversion-exact": fn_render_si,
        "std-signal-fft-bin-nyquist-calc": fn_render_fft,
        "std-smiles-formula-check": fn_render_smi,
        "std-soil-uscs-usda-texture-class": fn_render_soilc,
        "std-solar-lunar-ephemeris-phase": fn_render_eph,
    }
    return RENDER_FNS


def _init_b3():
    import math

    ROUTES = {
        "pv_poa": "std-solar-pv-azimuth-tilt-irrad",
        "spc_cp": "std-spc-xbar-r-cpk-process-cap",
        "spring": "std-spring-helical-rate-stress",
        "steam": "std-steam-iapws-saturation-table",
        "ecef": "std-sun-earth-ecef-lla-convert",
    }

    def fn_render_pv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dni = u.int_in(d["dni"], 0, 1400)
        inc = u.int_in(d["inc_deg"], 0, 90)
        dhi = u.int_in(d["dhi"], 0, 800)
        tlt = u.int_in(d["tilt_deg"], 0, 90)
        if None in (dni, inc, dhi, tlt):
            return u.inv(tid, "bad_input")
        beam = dni * math.cos(math.radians(inc))
        diff = dhi * (1.0 + math.cos(math.radians(tlt))) / 2.0
        return {
            "task_id": tid,
            "status": "valid",
            "beam_w_m2": int(round(beam)),
            "poa_w_m2": int(round(beam + diff)),
        }

    def fn_render_spc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mu = u.int_in(d["mean_x10"], -100000, 100000)
        sg = u.int_in(d["sigma_x10"], 1, 10000)
        ls = u.int_in(d["lsl_x10"], -100000, 100000)
        us = u.int_in(d["usl_x10"], -100000, 100000)
        if None in (mu, sg, ls, us) or us <= ls:
            return u.inv(tid, "bad_input")
        cp_x100 = u.div_he((us - ls) * 100, 6 * sg)
        cpu = u.div_he((us - mu) * 100, 3 * sg)
        cpl = u.div_he((mu - ls) * 100, 3 * sg)
        cpk = min(cpu, cpl)
        return {
            "task_id": tid,
            "status": "valid",
            "cp_x100": cp_x100,
            "cpk_x100": cpk,
            "capable": cpk >= 133,
        }

    def fn_render_spr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dw = u.int_in(d["wire_mm"], 1, 50)
        dm = u.int_in(d["mean_mm"], 4, 500)
        na = u.int_in(d["coils"], 2, 100)
        gp = u.int_in(d["g_gpa"], 20, 120)
        if None in (dw, dm, na, gp) or dm <= dw * 3:
            return u.inv(tid, "bad_input")
        c_idx = dm / float(dw)
        wahl_x100 = int(round(((4.0 * c_idx - 1.0) / (4.0 * c_idx - 4.0) + 0.615 / c_idx) * 100.0))
        # k (N/mm) = G(N/mm^2) * d^4 / (8 * D^3 * Na); G(MPa) = gp * 1000
        k_n_mm = u.div_he(gp * 1000 * (dw ** 4), 8 * (dm ** 3) * na)
        return {
            "task_id": tid,
            "status": "valid",
            "rate_n_mm": k_n_mm,
            "wahl_x100": wahl_x100,
        }

    def fn_render_stm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["temp_c"], 10, 300)
        if tc is None:
            return u.inv(tid, "bad_input")
        # Antoine equation for water vapor pressure (kPa)
        if tc <= 100:
            p_mmhg = 10.0 ** (8.07131 - 1730.63 / (233.426 + tc))
        else:
            p_mmhg = 10.0 ** (8.14019 - 1810.94 / (244.485 + tc))
        p_kpa = int(round(p_mmhg * 0.133322368))
        return {
            "task_id": tid,
            "status": "valid",
            "psat_kpa": p_kpa,
            "above_atm": p_kpa >= 101,
        }

    def fn_render_ecef(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mode = d["mode"]
        spec = u.str_id(d["coord_spec"], 120)
        if mode not in ("lla_to_ecef", "ecef_to_lla") or spec is None:
            return u.inv(tid, "bad_input")

        def _dec_e4(tok):
            s = tok.strip()
            if not s:
                return None
            neg = s[0] == "-"
            if neg or s[0] == "+":
                s = s[1:]
            if not s:
                return None
            if "." in s:
                a, b = s.split(".", 1)
                if not (u.digits(a) and u.digits(b)) or len(b) > 4:
                    return None
                val = int(a) * 10000 + int(b.ljust(4, "0"))
            else:
                if not u.digits(s):
                    return None
                val = int(s) * 10000
            return -val if neg else val

        kv = {}
        for seg in spec.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_coord")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if k in kv:
                return u.inv(tid, "bad_coord")
            kv[k] = v

        a = 6378137.0
        f = 1.0 / 298.257223563
        e2 = f * (2.0 - f)
        b_semi = a * (1.0 - f)
        ep2 = (a * a - b_semi * b_semi) / (b_semi * b_semi)

        if mode == "lla_to_ecef":
            if set(kv.keys()) != {"lat", "lon", "alt_m"}:
                return u.inv(tid, "bad_coord")
            la4 = _dec_e4(kv["lat"])
            lo4 = _dec_e4(kv["lon"])
            al4 = _dec_e4(kv["alt_m"])
            if None in (la4, lo4, al4) or abs(la4) > 900000 or abs(lo4) > 1800000:
                return u.inv(tid, "bad_coord")
            al = u.div_he(al4, 10000)
            if not (-12000 <= al <= 500000):
                return u.inv(tid, "bad_coord")
            phi = math.radians(la4 / 10000.0)
            lam = math.radians(lo4 / 10000.0)
            rn = a / math.sqrt(1.0 - e2 * math.sin(phi) ** 2)
            xm = int(round((rn + al) * math.cos(phi) * math.cos(lam)))
            ym = int(round((rn + al) * math.cos(phi) * math.sin(lam)))
            zm = int(round((rn * (1.0 - e2) + al) * math.sin(phi)))
        else:
            if set(kv.keys()) != {"x_m", "y_m", "z_m"}:
                return u.inv(tid, "bad_coord")
            x4 = _dec_e4(kv["x_m"])
            y4 = _dec_e4(kv["y_m"])
            z4 = _dec_e4(kv["z_m"])
            if None in (x4, y4, z4):
                return u.inv(tid, "bad_coord")
            xm = u.div_he(x4, 10000)
            ym = u.div_he(y4, 10000)
            zm = u.div_he(z4, 10000)
            r_norm = math.sqrt(float(xm) ** 2 + float(ym) ** 2 + float(zm) ** 2)
            if r_norm < 6000000.0 or r_norm > 7500000.0:
                return u.inv(tid, "bad_coord")
            p_xy = math.sqrt(float(xm) ** 2 + float(ym) ** 2)
            lam = math.atan2(float(ym), float(xm))
            if p_xy < 1e-6:
                phi = (math.pi / 2.0) if zm >= 0 else (-math.pi / 2.0)
                alt_f = abs(float(zm)) - b_semi
            else:
                theta = math.atan2(float(zm) * a, p_xy * b_semi)
                for _ in range(3):
                    phi = math.atan2(
                        float(zm) + ep2 * b_semi * (math.sin(theta) ** 3),
                        p_xy - e2 * a * (math.cos(theta) ** 3),
                    )
                    theta = math.atan2(b_semi * math.sin(phi), a * math.cos(phi))
                rn = a / math.sqrt(1.0 - e2 * math.sin(phi) ** 2)
                alt_f = p_xy / math.cos(phi) - rn
            la4 = int(round(math.degrees(phi) * 10000.0))
            lo4 = int(round(math.degrees(lam) * 10000.0))
            al = int(round(alt_f))

        out = {
            "task_id": tid,
            "status": "valid",
            "mode": mode,
            "lat_e4": la4,
            "lon_e4": lo4,
            "alt_m": al,
            "x_m": xm,
            "y_m": ym,
            "z_m": zm,
        }
        return out

    RENDER_FNS = {
        "std-solar-pv-azimuth-tilt-irrad": fn_render_pv,
        "std-spc-xbar-r-cpk-process-cap": fn_render_spc,
        "std-spring-helical-rate-stress": fn_render_spr,
        "std-steam-iapws-saturation-table": fn_render_stm,
        "std-sun-earth-ecef-lla-convert": fn_render_ecef,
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
