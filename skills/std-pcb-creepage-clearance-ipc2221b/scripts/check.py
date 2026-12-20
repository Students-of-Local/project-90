#!/usr/bin/env python3
"""Clean-room independent verifier for std-pcb-creepage-clearance-ipc2221b."""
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

    def fn_check_pcb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["v_peak"], 1, 5000)
        c = d["coated"]
        inn = d["internal"]
        if v is None or not isinstance(c, bool) or not isinstance(inn, bool):
            return u.inv(tid, "bad_input")
        col = 0 if inn else (1 if c else 2)
        tbl = ((50, (100, 130, 600)), (150, (200, 400, 600)), (300, (200, 400, 1250)), (500, (250, 800, 2500)))
        um = None
        for vmax, row in tbl:
            if v <= vmax:
                um = row[col]
                break
        if um is None:
            slope = 3 if col < 2 else 5
            um = tbl[-1][1][col] + (v - 500) * slope
        return {
            "task_id": tid,
            "status": "valid",
            "clear_um": um,
            "high_volt": v > 300,
        }

    def fn_check_pk(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["c1"], 1, 100000)
        b = u.int_in(d["c2"], 1, 100000)
        t = u.int_in(d["dt_hr"], 1, 240)
        k = u.int_in(d["ke_e4"], 10, 50000)
        if any(x is None for x in (a, b, t, k)):
            return u.inv(tid, "bad_input")
        seg = rhe((a + b) * t, 2)
        ext = rhe(b * 10000, k)
        th = int(round(6931.471805599453 / (k / 10.0)))
        return {
            "task_id": tid,
            "status": "valid",
            "auc_seg": seg,
            "auc_inf": seg + ext,
            "t_half_x10": th,
        }

    def fn_check_olc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["code"]
        chars = "23456789CFGHJMPQRVWX"
        pos = {ch: i for i, ch in enumerate(chars)}
        if type(s) is not str or len(s) != 9 or s[-1] != "+" or any(ch not in pos for ch in s[:8]):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            an = -n if neg else n
            a, b = divmod(an, q)
            if 2 * b > q or (2 * b == q and (a & 1)):
                a += 1
            return -a if neg else a
        w = (200000, 10000, 500, 25)
        la = -900000 + sum(pos[s[2 * k]] * w[k] for k in range(4))
        lo = -1800000 + sum(pos[s[2 * k + 1]] * w[k] for k in range(4))
        return {
            "task_id": tid,
            "status": "valid",
            "lat_e3": rhe(la, 10),
            "lon_e3": rhe(lo, 10),
        }

    def fn_check_pip(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        qs = u.str_id(d["query_pt"], 40)
        ps = u.str_id(d["poly_spec"], 210)
        if qs is None or ps is None:
            return u.inv(tid, "bad_input")

        def num_e4(s):
            s = s.strip()
            if not s:
                return None
            sgn = -1 if s[0] == "-" else 1
            b = s[1:] if s[0] in ("+", "-") else s
            if not b:
                return None
            dot = b.find(".")
            if dot == -1:
                return sgn * int(b) * 10000 if u.digits(b) else None
            if "." in b[dot + 1:]:
                return None
            ip, fp = b[:dot], b[dot + 1:]
            if not (u.digits(ip) and u.digits(fp)) or len(fp) > 4:
                return None
            return sgn * (int(ip) * 10000 + int(fp) * (10 ** (4 - len(fp))))

        def pair(s):
            cm = s.find(",")
            if cm <= 0 or "," in s[cm + 1:]:
                return None
            x, y = num_e4(s[:cm]), num_e4(s[cm + 1:])
            if x is None or y is None or x < -1800000 or x > 1800000 or y < -900000 or y > 900000:
                return None
            return x, y

        qp = pair(qs)
        if qp is None:
            return u.inv(tid, "bad_coord")
        ext_ring = None
        hole_rings = []
        for part in ps.split("|"):
            eq = part.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_poly")
            tag, body = part[:eq], part[eq + 1:]
            vs = [pair(t) for t in body.split(";")]
            if any(v is None for v in vs) or len(vs) < 4 or vs[0] != vs[-1]:
                return u.inv(tid, "bad_poly")
            if tag == "ext":
                if ext_ring is not None:
                    return u.inv(tid, "bad_poly")
                ext_ring = vs
            elif tag == "hole":
                hole_rings.append(vs)
            else:
                return u.inv(tid, "bad_poly")
        if ext_ring is None:
            return u.inv(tid, "bad_poly")

        def wind(p, vs):
            px, py = p
            w = 0
            ed = False
            for idx in range(len(vs) - 1):
                ax, ay = vs[idx]
                bx, by = vs[idx + 1]
                c = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
                if c == 0 and min(ax, bx) <= px <= max(ax, bx) and min(ay, by) <= py <= max(ay, by):
                    ed = True
                if ay <= py < by and c > 0:
                    w += 1
                elif by <= py < ay and c < 0:
                    w -= 1
            return w, ed

        ow, oe = wind(qp, ext_ring)
        ino = (ow != 0) or oe
        inh = False
        he_any = False
        for hr in hole_rings:
            hw, he = wind(qp, hr)
            if he:
                he_any = True
            elif hw != 0:
                inh = True
        return {
            "task_id": tid,
            "status": "valid",
            "outer_winding": ow,
            "in_outer": ino,
            "in_hole": inh,
            "on_boundary": oe or he_any,
            "contained": ino and (not inh),
        }

    def fn_check_poly(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["geom_spec"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")

        def p_e4(s):
            s = s.strip()
            if not s:
                return None
            sgn = -1 if s[0] == "-" else 1
            b = s[1:] if s[0] in ("+", "-") else s
            if not b:
                return None
            dot = b.find(".")
            if dot == -1:
                return sgn * int(b) * 10000 if u.digits(b) else None
            if "." in b[dot + 1:]:
                return None
            ip, fp = b[:dot], b[dot + 1:]
            if not (u.digits(ip) and u.digits(fp)) or len(fp) > 4:
                return None
            return sgn * (int(ip) * 10000 + int(fp) * (10 ** (4 - len(fp))))

        blocks = [b.strip() for b in txt.split("||")]
        if not blocks or any(not b for b in blocks):
            return u.inv(tid, "bad_geom")
        sum_2e8 = 0
        sum_km2 = 0.0
        holes_n = 0
        rad = math.pi / 180.0
        r2_half = 0.5 * 6371.0072 * 6371.0072
        for blk in blocks:
            e_a2 = None
            e_km = 0.0
            h_a2 = 0
            h_km = 0.0
            for item in blk.split("|"):
                eq = item.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_geom")
                tg, val = item[:eq], item[eq + 1:]
                vs = []
                for p in val.split(";"):
                    cm = p.find(",")
                    if cm <= 0 or "," in p[cm + 1:]:
                        return u.inv(tid, "bad_geom")
                    xv, yv = p_e4(p[:cm]), p_e4(p[cm + 1:])
                    if xv is None or yv is None or xv < -1800000 or xv > 1800000 or yv < -900000 or yv > 900000:
                        return u.inv(tid, "bad_geom")
                    vs.append((xv, yv))
                if len(vs) < 4 or vs[0] != vs[-1]:
                    return u.inv(tid, "bad_geom")
                s2 = 0
                acc = 0.0
                for j in range(len(vs) - 1):
                    x1, y1 = vs[j]
                    x2, y2 = vs[j + 1]
                    s2 += x1 * y2 - x2 * y1
                    acc += ((x2 - x1) / 10000.0 * rad) * (2.0 + math.sin(y1 / 10000.0 * rad) + math.sin(y2 / 10000.0 * rad))
                ra2 = -s2 if s2 < 0 else s2
                rkm = abs(acc) * r2_half
                if tg == "poly":
                    if e_a2 is not None:
                        return u.inv(tid, "bad_geom")
                    e_a2, e_km = ra2, rkm
                elif tg == "hole":
                    h_a2 += ra2
                    h_km += rkm
                    holes_n += 1
                else:
                    return u.inv(tid, "bad_geom")
            if e_a2 is None or h_a2 > e_a2:
                return u.inv(tid, "bad_geom")
            sum_2e8 += e_a2 - h_a2
            sum_km2 += e_km - h_km if e_km > h_km else 0.0
        return {
            "task_id": tid,
            "status": "valid",
            "polygon_count": len(blocks),
            "hole_count": holes_n,
            "planar_deg2_e4": rhe(sum_2e8, 20000),
            "geodesic_km2_x10": int(round(sum_km2 * 10.0)),
        }

    CHECK_FNS = {
        "std-pcb-creepage-clearance-ipc2221b": fn_check_pcb,
        "std-pharmacokinetic-auc-half-life": fn_check_pk,
        "std-plus-code-olc-codec": fn_check_olc,
        "std-point-in-polygon-winding": fn_check_pip,
        "std-polygon-shoelace-spherical-area": fn_check_poly,
    }
    return CHECK_FNS


def _init_b1():
    import math

    ROUTES = {
        "pf_cap": "std-power-factor-capacitor-kvar",
        "prot_mw": "std-protein-mw-pi-extinction",
        "nut_dv": "std-recipe-usda-nutrition-panel",
        "seis_mw": "std-seismic-magnitude-energy-moment",
        "seq_gc": "std-sequence-gc-cpg-kmer-profile",
    }

    def fn_check_pf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        kw = u.int_in(d["kw"], 1, 100000)
        a = u.int_in(d["pf1_bps"], 5000, 9999)
        b = u.int_in(d["pf2_bps"], 5000, 10000)
        if any(x is None for x in (kw, a, b)) or b <= a:
            return u.inv(tid, "bad_input")
        c1 = a / 10000.0
        c2 = b / 10000.0
        tan1 = math.sqrt(max(0.0, 1.0 - c1 * c1)) / c1
        tan2 = math.sqrt(max(0.0, 1.0 - c2 * c2)) / c2
        return {
            "task_id": tid,
            "status": "valid",
            "kvar_req": int(round(kw * (tan1 - tan2))),
            "kva_before": rhe(kw * 10000, a),
            "kva_after": rhe(kw * 10000, b),
        }

    def fn_check_prot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["seq"]
        tbl = {
            "A": 71, "C": 103, "D": 115, "E": 129, "F": 147, "G": 57, "H": 137, "I": 113,
            "K": 128, "L": 113, "M": 131, "N": 114, "P": 97, "Q": 128, "R": 156, "S": 87,
            "T": 101, "V": 99, "W": 186, "Y": 163,
        }
        if type(s) is not str or len(s) < 1 or len(s) > 200 or not set(s).issubset(tbl):
            return u.inv(tid, "bad_input")
        mass = 18
        w_c = y_c = c_c = 0
        for ch in s:
            mass += tbl[ch]
            if ch == "W":
                w_c += 1
            elif ch == "Y":
                y_c += 1
            elif ch == "C":
                c_c += 1
        return {
            "task_id": tid,
            "status": "valid",
            "len_aa": len(s),
            "mw_da": mass,
            "eps_a280": w_c * 5500 + y_c * 1490 + (c_c // 2) * 125,
        }

    def fn_check_nut(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["grams"], 1, 50000)
        c = u.int_in(d["cal_100g"], 0, 900)
        s = u.int_in(d["servings"], 1, 100)
        if any(x is None for x in (g, c, s)):
            return u.inv(tid, "bad_input")
        tot = rhe(g * c, 100)
        srv = rhe(tot, s)
        return {
            "task_id": tid,
            "status": "valid",
            "kcal_total": tot,
            "kcal_serving": srv,
            "dv_pct": rhe(srv * 100, 2000),
        }

    def fn_check_seis(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mw_x10"], 10, 95)
        if m is None:
            return u.inv(tid, "bad_input")
        m0 = u.div_he(3 * m + 182, 2)
        ej = u.div_he(3 * m + 96, 2)
        if m >= 70:
            q = "major"
        elif m >= 60:
            q = "strong"
        elif m >= 50:
            q = "moderate"
        else:
            q = "light"
        return {
            "task_id": tid,
            "status": "valid",
            "log10_m0_x10": m0,
            "log10_e_x10": ej,
            "quake_class": q,
        }

    def fn_check_dna(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["dna"]
        if type(s) is not str or len(s) < 2 or len(s) > 200 or not set(s).issubset({"A", "C", "G", "T"}):
            return u.inv(tid, "bad_input")
        gc = 0
        for ch in s:
            if ch in ("G", "C"):
                gc += 1
        cg = 0
        for i in range(len(s) - 1):
            if s[i] == "C" and s[i + 1] == "G":
                cg += 1
        return {
            "task_id": tid,
            "status": "valid",
            "len_bp": len(s),
            "gc_bps": rhe(gc * 10000, len(s)),
            "cpg_cnt": cg,
        }

    CHECK_FNS = {
        "std-power-factor-capacitor-kvar": fn_check_pf,
        "std-protein-mw-pi-extinction": fn_check_prot,
        "std-recipe-usda-nutrition-panel": fn_check_nut,
        "std-seismic-magnitude-energy-moment": fn_check_seis,
        "std-sequence-gc-cpg-kmer-profile": fn_check_dna,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "si_conv": "std-si-unit-conversion-exact",
        "fft_bin": "std-signal-fft-bin-nyquist-calc",
        "smiles": "std-smiles-formula-check",
        "soil_cl": "std-soil-uscs-usda-texture-class",
        "ephem": "std-solar-lunar-ephemeris-phase",
    }

    def fn_check_si(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        kd = d["kind"]
        v = u.int_in(d["val_x100"], 1, 10**7)
        if kd == "lb_to_g":
            num, den = 45359237, 10000000
        elif kd == "psi_to_pa":
            num, den = 6894757, 100000
        elif kd == "btu_to_j":
            num, den = 1055056, 100000
        else:
            return u.inv(tid, "bad_input")
        if v is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "si_int": rhe(v * num, den),
            "kind": kd,
        }

    def fn_check_fft(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        fs = u.int_in(d["fs_hz"], 100, 10**7)
        n = u.int_in(d["n_fft"], 16, 65536)
        if any(x is None for x in (fs, n)):
            return u.inv(tid, "bad_input")
        tmp = n
        while tmp % 2 == 0:
            tmp //= 2
        if tmp != 1:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "nyquist_hz": fs // 2,
            "bin_mhz": rhe(fs * 1000, n),
            "uniq_bins": (n >> 1) + 1,
        }

    def fn_check_smi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["smiles"]
        ok_chars = set("CNOSPFIBrcnosp()[]=#+-123456789")
        if type(s) is not str or len(s) < 1 or len(s) > 100 or not set(s).issubset(ok_chars):
            return u.inv(tid, "bad_input")
        bal = 0
        p_ok = True
        parity = 0
        carbons = 0
        for ch in s:
            if ch == "(":
                bal += 1
            elif ch == ")":
                bal -= 1
                if bal < 0:
                    p_ok = False
            elif "1" <= ch <= "9":
                parity ^= 1 << (ord(ch) - 48)
            elif ch in ("C", "c"):
                carbons += 1
        return {
            "task_id": tid,
            "status": "valid",
            "paren_ok": p_ok and bal == 0,
            "ring_ok": parity == 0,
            "carbon_cnt": carbons,
        }

    def fn_check_soilc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["sand_pct"], 0, 100)
        b = u.int_in(d["silt_pct"], 0, 100)
        c = u.int_in(d["clay_pct"], 0, 100)
        if any(x is None for x in (a, b, c)) or (a + b + c) != 100:
            return u.inv(tid, "bad_input")
        tx = "clay" if c >= 40 else ("sand" if a >= 85 else ("silt" if b >= 80 else ("clay_loam" if c >= 27 else "loam")))
        return {
            "task_id": tid,
            "status": "valid",
            "fines_pct": 100 - a,
            "texture": tx,
        }

    def fn_check_eph(tid, d, u):
        import datetime
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        yr = u.int_in(d["year"], 1900, 2100)
        mo = u.int_in(d["month"], 1, 12)
        dy = u.int_in(d["day"], 1, 31)
        if any(x is None for x in (yr, mo, dy)):
            return u.inv(tid, "bad_input")
        try:
            dt = datetime.date(yr, mo, dy)
        except ValueError:
            return u.inv(tid, "bad_input")
        # 2000-01-01 is JDN 2451545
        jdn = 2451545 + (dt - datetime.date(2000, 1, 1)).days
        return {
            "task_id": tid,
            "status": "valid",
            "jdn": jdn,
            "mjd": jdn - 2400001,
        }

    CHECK_FNS = {
        "std-si-unit-conversion-exact": fn_check_si,
        "std-signal-fft-bin-nyquist-calc": fn_check_fft,
        "std-smiles-formula-check": fn_check_smi,
        "std-soil-uscs-usda-texture-class": fn_check_soilc,
        "std-solar-lunar-ephemeris-phase": fn_check_eph,
    }
    return CHECK_FNS


def _init_b3():
    import math

    ROUTES = {
        "pv_poa": "std-solar-pv-azimuth-tilt-irrad",
        "spc_cp": "std-spc-xbar-r-cpk-process-cap",
        "spring": "std-spring-helical-rate-stress",
        "steam": "std-steam-iapws-saturation-table",
        "ecef": "std-sun-earth-ecef-lla-convert",
    }

    def fn_check_pv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dn = u.int_in(d["dni"], 0, 1400)
        ic = u.int_in(d["inc_deg"], 0, 90)
        dh = u.int_in(d["dhi"], 0, 800)
        tl = u.int_in(d["tilt_deg"], 0, 90)
        if any(x is None for x in (dn, ic, dh, tl)):
            return u.inv(tid, "bad_input")
        b = dn * math.cos(ic * math.pi / 180.0)
        f = dh * 0.5 * (1.0 + math.cos(tl * math.pi / 180.0))
        return {
            "task_id": tid,
            "status": "valid",
            "beam_w_m2": int(round(b)),
            "poa_w_m2": int(round(b + f)),
        }

    def fn_check_spc(tid, d, u):
        def rhe(n, q):
            neg = (n < 0) ^ (q < 0)
            an, aq = abs(n), abs(q)
            a, b = divmod(an, aq)
            if 2 * b > aq or (2 * b == aq and (a & 1)):
                a += 1
            return -a if neg else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mean_x10"], -100000, 100000)
        s = u.int_in(d["sigma_x10"], 1, 10000)
        lo = u.int_in(d["lsl_x10"], -100000, 100000)
        hi = u.int_in(d["usl_x10"], -100000, 100000)
        if any(x is None for x in (m, s, lo, hi)) or hi <= lo:
            return u.inv(tid, "bad_input")
        cp = rhe((hi - lo) * 100, 6 * s)
        c1 = rhe((hi - m) * 100, 3 * s)
        c2 = rhe((m - lo) * 100, 3 * s)
        ck = c1 if c1 < c2 else c2
        return {
            "task_id": tid,
            "status": "valid",
            "cp_x100": cp,
            "cpk_x100": ck,
            "capable": ck >= 133,
        }

    def fn_check_spr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wire_mm"], 1, 50)
        m = u.int_in(d["mean_mm"], 4, 500)
        n = u.int_in(d["coils"], 2, 100)
        g = u.int_in(d["g_gpa"], 20, 120)
        if any(x is None for x in (w, m, n, g)) or m <= 3 * w:
            return u.inv(tid, "bad_input")
        idx = m / float(w)
        kw = (4.0 * idx - 1.0) / (4.0 * idx - 4.0) + 0.615 / idx
        rate = rhe(g * 1000 * w * w * w * w, 8 * m * m * m * n)
        return {
            "task_id": tid,
            "status": "valid",
            "rate_n_mm": rate,
            "wahl_x100": int(round(kw * 100.0)),
        }

    def fn_check_stm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["temp_c"], 10, 300)
        if t is None:
            return u.inv(tid, "bad_input")
        a, b, c = (8.07131, 1730.63, 233.426) if t <= 100 else (8.14019, 1810.94, 244.485)
        kpa = int(round(math.pow(10.0, a - b / (c + t)) * 0.133322368))
        return {
            "task_id": tid,
            "status": "valid",
            "psat_kpa": kpa,
            "above_atm": kpa >= 101,
        }

    def fn_check_ecef(tid, d, u):
        def rhe(n, q):
            neg = n < 0
            an = -n if neg else n
            a, b = divmod(an, q)
            if 2 * b > q or (2 * b == q and (a & 1)):
                a += 1
            return -a if neg else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        md = d["mode"]
        cs = u.str_id(d["coord_spec"], 120)
        if md not in ("lla_to_ecef", "ecef_to_lla") or cs is None:
            return u.inv(tid, "bad_input")

        def num4(s):
            s = s.strip()
            if not s:
                return None
            sgn = -1 if s[0] == "-" else 1
            b = s[1:] if s[0] in ("+", "-") else s
            if not b:
                return None
            dot = b.find(".")
            if dot == -1:
                return sgn * int(b) * 10000 if u.digits(b) else None
            if "." in b[dot + 1:]:
                return None
            ip, fp = b[:dot], b[dot + 1:]
            if not (u.digits(ip) and u.digits(fp)) or len(fp) > 4:
                return None
            return sgn * (int(ip) * 10000 + int(fp) * (10 ** (4 - len(fp))))

        mp = {}
        for item in cs.split(";"):
            t = item.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_coord")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if k in mp:
                return u.inv(tid, "bad_coord")
            mp[k] = v

        a = 6378137.0
        f = 1.0 / 298.257223563
        b_ax = a * (1.0 - f)
        e2 = 1.0 - (b_ax * b_ax) / (a * a)
        if md == "lla_to_ecef":
            if set(mp) != {"lat", "lon", "alt_m"}:
                return u.inv(tid, "bad_coord")
            la4, lo4, al4 = num4(mp["lat"]), num4(mp["lon"]), num4(mp["alt_m"])
            if any(v is None for v in (la4, lo4, al4)) or la4 < -900000 or la4 > 900000 or lo4 < -1800000 or lo4 > 1800000:
                return u.inv(tid, "bad_coord")
            al = rhe(al4, 10000)
            if al < -12000 or al > 500000:
                return u.inv(tid, "bad_coord")
            rlat = (la4 / 10000.0) * math.pi / 180.0
            rlon = (lo4 / 10000.0) * math.pi / 180.0
            sp, cp = math.sin(rlat), math.cos(rlat)
            sl, cl = math.sin(rlon), math.cos(rlon)
            rn = a / math.sqrt(1.0 - e2 * sp * sp)
            xm = int(round((rn + al) * cp * cl))
            ym = int(round((rn + al) * cp * sl))
            zm = int(round((rn * (1.0 - e2) + al) * sp))
        else:
            if set(mp) != {"x_m", "y_m", "z_m"}:
                return u.inv(tid, "bad_coord")
            x4, y4, z4 = num4(mp["x_m"]), num4(mp["y_m"]), num4(mp["z_m"])
            if any(v is None for v in (x4, y4, z4)):
                return u.inv(tid, "bad_coord")
            xm, ym, zm = rhe(x4, 10000), rhe(y4, 10000), rhe(z4, 10000)
            r = math.hypot(xm, ym, zm)
            if r < 6000000.0 or r > 7500000.0:
                return u.inv(tid, "bad_coord")
            p = math.hypot(xm, ym)
            lon = math.atan2(zm * 0.0 + ym, xm)
            if p < 1e-6:
                lat = math.copysign(math.pi * 0.5, zm)
                h_f = abs(zm) - b_ax
            else:
                lat = math.atan2(zm, p * (1.0 - e2))
                for _ in range(8):
                    sp = math.sin(lat)
                    rn = a / math.sqrt(1.0 - e2 * sp * sp)
                    lat = math.atan2(zm + e2 * rn * sp, p)
                rn = a / math.sqrt(1.0 - e2 * math.sin(lat) ** 2)
                h_f = p / math.cos(lat) - rn
            la4 = int(round(lat * 180.0 / math.pi * 10000.0))
            lo4 = int(round(lon * 180.0 / math.pi * 10000.0))
            al = int(round(h_f))
        return {
            "task_id": tid,
            "status": "valid",
            "mode": md,
            "lat_e4": la4,
            "lon_e4": lo4,
            "alt_m": al,
            "x_m": xm,
            "y_m": ym,
            "z_m": zm,
        }

    CHECK_FNS = {
        "std-solar-pv-azimuth-tilt-irrad": fn_check_pv,
        "std-spc-xbar-r-cpk-process-cap": fn_check_spc,
        "std-spring-helical-rate-stress": fn_check_spr,
        "std-steam-iapws-saturation-table": fn_check_stm,
        "std-sun-earth-ecef-lla-convert": fn_check_ecef,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "IPC-2221B / IEC 60664-1 peak voltage to PCB clearance & creepage mm": "std-pcb-creepage-clearance-ipc2221b",
  "Plasma conc vs time series to trapezoidal AUC_0-inf & t1/2 math": "std-pharmacokinetic-auc-half-life",
  "Google Open Location Code (Plus Code) <-> WGS84 lat/lon bounds": "std-plus-code-olc-codec",
  "Query coordinates + GeoJSON Polygon with holes winding containment": "std-point-in-polygon-winding",
  "GeoJSON Polygon / MultiPolygon to planar & geodesic km^2 area": "std-polygon-shoelace-spherical-area",
  "Real kW, initial PF & target PF to capacitor bank kVAR & amp drop": "std-power-factor-capacitor-kvar",
  "Amino-acid sequence to monoisotopic MW, theoretical pI & A280 eps": "std-protein-mw-pi-extinction",
  "Ingredient gram weights + USDA nutrient table to per-serving %DV": "std-recipe-usda-nutrition-panel",
  "Earthquake seismic moment M0 <-> Mw magnitude & radiated energy J": "std-seismic-magnitude-energy-moment",
  "DNA/RNA FASTA sequences to GC%, CpG obs/exp ratio & k-mer entropy": "std-sequence-gc-cpg-kmer-profile",
  "NIST SP 811 unit converter across mass, pressure, energy & torque": "std-si-unit-conversion-exact",
  "Sample rate fs, FFT length N & window to bin Hz, Nyquist & ENBW": "std-signal-fft-bin-nyquist-calc",
  "SMILES chemical notation bracket/ring parity & formula counter": "std-smiles-formula-check",
  "Sieve % passing, Atterberg LL/PI & sand/silt/clay to USCS/USDA class": "std-soil-uscs-usda-texture-class",
  "UTC timestamps to Julian Day (JDN/MJD), lunar age & illumination %": "std-solar-lunar-ephemeris-phase",
  "Site lat, day-of-year & array tilt/azimuth to POA incidence angle": "std-solar-pv-azimuth-tilt-irrad",
  "Subgroup measurements + USL/LSL to Xbar-R control limits & Cp/Cpk": "std-spc-xbar-r-cpk-process-cap",
  "Helical compression spring wire, OD, coils & G to rate k & Wahl stress": "std-spring-helical-rate-stress",
  "Saturation water/steam table lookup & interpolation (T/P -> h, s, v)": "std-steam-iapws-saturation-table",
  "WGS84 Geodetic (lat, lon, h) <-> ECEF (X, Y, Z) meters codec": "std-sun-earth-ecef-lla-convert"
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
