#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-cryo-tank-boiloff-bor-calc."""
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
  "mfg-cryo-tank-boiloff-bor-calc": "mfg-cryo-tank-boiloff-bor-calc",
  "mfg-culvert-inlet-outlet-hwd": "mfg-culvert-inlet-outlet-hwd",
  "mfg-cyclone-lapple-d50-cutsize": "mfg-cyclone-lapple-d50-cutsize",
  "mfg-detention-pond-pulsorouting": "mfg-detention-pond-pulsorouting",
  "mfg-slope-stability-bishop-fs": "mfg-slope-stability-bishop-fs",
  "mfg-solar-overhang-shading-geom": "mfg-solar-overhang-shading-geom",
  "mfg-spread-footing-bearing-shear": "mfg-spread-footing-bearing-shear",
  "mfg-stairwell-pressurization-cfm": "mfg-stairwell-pressurization-cfm",
  "mfg-terzaghi-meyerhof-bearing": "mfg-terzaghi-meyerhof-bearing",
  "mfg-thermal-bridge-psi-effective": "mfg-thermal-bridge-psi-effective",
  "mfg-timber-shearwall-holdown": "mfg-timber-shearwall-holdown",
  "onet-130-prepare-regarding-design-structure-specifications": "onet-130-prepare-regarding-design-structure-specifications",
  "onet-134-prepare-contract-documents-building-contractors": "onet-134-prepare-contract-documents-building-contractors",
  "onet-140-prepare-operating-maintenance-manuals-studies": "onet-140-prepare-operating-maintenance-manuals-studies",
  "onet-1447-develop-detailed-design-drawings-specifications": "onet-1447-develop-detailed-design-drawings-specifications",
  "onet-1449-review-analyze-specifications-sketches-drawings": "onet-1449-review-analyze-specifications-sketches-drawings",
  "onet-1450-compute-mathematical-formulas-develop-design": "onet-1450-compute-mathematical-formulas-develop-design",
  "onet-1453-design-scale-full-size-blueprints": "onet-1453-design-scale-full-size-blueprints",
  "onet-16290-distribute-compiled-geodetic-data-government": "onet-16290-distribute-compiled-geodetic-data-government",
  "onet-16292-verify-mathematical-correctness-newly-collected": "onet-16292-verify-mathematical-correctness-newly-collected"
}
REQ_FIELDS = {
  "mfg-cryo-tank-boiloff-bor-calc": [
    "fluid",
    "tank_spec"
  ],
  "mfg-culvert-inlet-outlet-hwd": [
    "hw_mm",
    "dia_mm",
    "max_rat",
    "q_lps"
  ],
  "mfg-cyclone-lapple-d50-cutsize": [
    "cyclone_spec"
  ],
  "mfg-detention-pond-pulsorouting": [
    "in_m3",
    "out_m3",
    "cap_m3",
    "peak_q"
  ],
  "mfg-slope-stability-bishop-fs": [
    "res_kn",
    "drv_kn",
    "min_fs",
    "slices"
  ],
  "mfg-solar-overhang-shading-geom": [
    "geom_spec"
  ],
  "mfg-spread-footing-bearing-shear": [
    "q_kpa",
    "qa_kpa",
    "vu_kn",
    "phi_vc"
  ],
  "mfg-stairwell-pressurization-cfm": [
    "shaft_spec"
  ],
  "mfg-terzaghi-meyerhof-bearing": [
    "soil_spec"
  ],
  "mfg-thermal-bridge-psi-effective": [
    "u_wall",
    "psi_add",
    "u_lim",
    "len_m"
  ],
  "mfg-timber-shearwall-holdown": [
    "v_kn",
    "h_mm",
    "l_mm",
    "cap_kn"
  ],
  "onet-130-prepare-regarding-design-structure-specifications": [
    "sects",
    "done_s",
    "revs",
    "open_rfi"
  ],
  "onet-134-prepare-contract-documents-building-contractors": [
    "docs",
    "signed",
    "addenda",
    "gaps"
  ],
  "onet-140-prepare-operating-maintenance-manuals-studies": [
    "assets",
    "manuals",
    "pages",
    "errs"
  ],
  "onet-1447-develop-detailed-design-drawings-specifications": [
    "sheets",
    "issued",
    "clashes",
    "hrs_rem"
  ],
  "onet-1449-review-analyze-specifications-sketches-drawings": [
    "items",
    "checked",
    "defects",
    "crit_n"
  ],
  "onet-1450-compute-mathematical-formulas-develop-design": [
    "force_n",
    "arm_mm",
    "cap_nm",
    "sf_x10"
  ],
  "onet-1453-design-scale-full-size-blueprints": [
    "part_mm",
    "scale_n",
    "plot_mm",
    "views"
  ],
  "onet-16290-distribute-compiled-geodetic-data-government": [
    "pkgs",
    "sent_n",
    "ack_n",
    "err_n"
  ],
  "onet-16292-verify-mathematical-correctness-newly-collected": [
    "pts_n",
    "pass_n",
    "rms_mm",
    "max_mm"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-cryo-tank-boiloff-bor-calc": [
    "fluid",
    "tank_spec"
  ],
  "mfg-culvert-inlet-outlet-hwd": [
    "dia_mm",
    "hw_mm",
    "max_rat",
    "q_lps"
  ],
  "mfg-cyclone-lapple-d50-cutsize": [
    "cyclone_spec"
  ],
  "mfg-detention-pond-pulsorouting": [
    "cap_m3",
    "in_m3",
    "out_m3",
    "peak_q"
  ],
  "mfg-slope-stability-bishop-fs": [
    "drv_kn",
    "min_fs",
    "res_kn",
    "slices"
  ],
  "mfg-solar-overhang-shading-geom": [
    "geom_spec"
  ],
  "mfg-spread-footing-bearing-shear": [
    "phi_vc",
    "q_kpa",
    "qa_kpa",
    "vu_kn"
  ],
  "mfg-stairwell-pressurization-cfm": [
    "shaft_spec"
  ],
  "mfg-terzaghi-meyerhof-bearing": [
    "soil_spec"
  ],
  "mfg-thermal-bridge-psi-effective": [
    "len_m",
    "psi_add",
    "u_lim",
    "u_wall"
  ],
  "mfg-timber-shearwall-holdown": [
    "cap_kn",
    "h_mm",
    "l_mm",
    "v_kn"
  ],
  "onet-130-prepare-regarding-design-structure-specifications": [
    "done_s",
    "open_rfi",
    "revs",
    "sects"
  ],
  "onet-134-prepare-contract-documents-building-contractors": [
    "addenda",
    "docs",
    "gaps",
    "signed"
  ],
  "onet-140-prepare-operating-maintenance-manuals-studies": [
    "assets",
    "errs",
    "manuals",
    "pages"
  ],
  "onet-1447-develop-detailed-design-drawings-specifications": [
    "clashes",
    "hrs_rem",
    "issued",
    "sheets"
  ],
  "onet-1449-review-analyze-specifications-sketches-drawings": [
    "checked",
    "crit_n",
    "defects",
    "items"
  ],
  "onet-1450-compute-mathematical-formulas-develop-design": [
    "arm_mm",
    "cap_nm",
    "force_n",
    "sf_x10"
  ],
  "onet-1453-design-scale-full-size-blueprints": [
    "part_mm",
    "plot_mm",
    "scale_n",
    "views"
  ],
  "onet-16290-distribute-compiled-geodetic-data-government": [
    "ack_n",
    "err_n",
    "pkgs",
    "sent_n"
  ],
  "onet-16292-verify-mathematical-correctness-newly-collected": [
    "max_mm",
    "pass_n",
    "pts_n",
    "rms_mm"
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
        "cry_bor": "mfg-cryo-tank-boiloff-bor-calc",
        "clv_hwd": "mfg-culvert-inlet-outlet-hwd",
        "cyc_d50": "mfg-cyclone-lapple-d50-cutsize",
        "det_pnd": "mfg-detention-pond-pulsorouting",
        "slp_fs": "mfg-slope-stability-bishop-fs",
    }

    def fn_check_cry(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        fl = d["fluid"]
        txt = u.str_id(d["tank_spec"], 160)
        tbl = {"LN2": (77.4, 808.0, 199.1), "LOX": (90.2, 1141.0, 213.0), "LH2": (20.3, 70.8, 446.0)}
        if type(fl) is not str or fl not in tbl or txt is None:
            return u.inv(tid, "bad_input")

        def num_f(s):
            s = s.strip()
            dot = s.find(".")
            if dot == -1:
                return float(int(s)) if u.digits(s) else None
            if "." in s[dot + 1:]:
                return None
            a, b = s[:dot], s[dot + 1:]
            if not (u.digits(a) and u.digits(b)) or len(b) > 3:
                return None
            return float(int(a)) + float(int(b)) / (10.0 ** len(b))

        mp = {}
        for seg in txt.split(";"):
            t = seg.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"shape", "d_m", "len_m", "u_mw", "t_amb_k", "fill_pct"}:
            return u.inv(tid, "bad_input")
        if mp["shape"] not in ("sphere", "cyl"):
            return u.inv(tid, "bad_input")
        D, L = num_f(mp["d_m"]), num_f(mp["len_m"])
        if D is None or L is None or any(not u.digits(mp[k]) for k in ("u_mw", "t_amb_k", "fill_pct")):
            return u.inv(tid, "bad_input")
        u_mw, ta, fp = int(mp["u_mw"]), int(mp["t_amb_k"]), int(mp["fill_pct"])
        tb, rho, hfg = tbl[fl]
        if D < 0.5 or D > 30.0 or L < 0.0 or L > 60.0 or u_mw < 1 or u_mw > 5000 or ta < tb + 10.0 or ta > 400 or fp < 10 or fp > 98:
            return u.inv(tid, "bad_input")
        if mp["shape"] == "sphere":
            if L != 0.0:
                return u.inv(tid, "bad_input")
            a_m2 = math.pi * D * D
            v_m3 = math.pi * D * D * D / 6.0
        else:
            if L <= 0.0:
                return u.inv(tid, "bad_input")
            a_m2 = math.pi * D * (L + D)
            v_m3 = math.pi * D * D * (L / 4.0 + D / 6.0)
        m_kg = v_m3 * (fp * 0.01) * rho
        q_watts = (u_mw * 1e-3) * a_m2 * (ta - tb)
        md_kg = q_watts * 86.4 / hfg
        return {
            "task_id": tid,
            "status": "valid",
            "fluid": fl,
            "area_dm2": int(round(a_m2 * 100.0)),
            "liq_mass_kg": int(round(m_kg)),
            "heat_leak_mw": int(round(q_watts * 1000.0)),
            "boiloff_g_day": int(round(md_kg * 1000.0)),
            "bor_bps": int(round(md_kg * 10000.0 / m_kg)),
        }

    def fn_check_clv(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["hw_mm"], 100, 20000)
        dm = u.int_in(d["dia_mm"], 100, 10000)
        m = u.int_in(d["max_rat"], 50, 500)
        q = u.int_in(d["q_lps"], 1, 500000)
        if any(v is None for v in (h, dm, m, q)):
            return u.inv(tid, "bad_input")
        rat = rhe(h * 100, dm)
        out = {"task_id": tid, "status": "valid"}
        out["hwd_x100"] = rat
        out["submerged"] = h > dm
        out["culv_ok"] = m >= rat
        return out

    def fn_check_cyc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cyclone_spec"], 160)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            t = seg.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"acfm", "mu_e7", "sg", "d_in", "rho_g_gm3", "ne", "k_dp"}:
            return u.inv(tid, "bad_input")
        if any(not u.digits(mp[k]) for k in ("acfm", "mu_e7", "d_in", "rho_g_gm3", "ne", "k_dp")):
            return u.inv(tid, "bad_input")
        s_sg = mp["sg"]
        dot = s_sg.find(".")
        if dot == -1:
            if not u.digits(s_sg):
                return u.inv(tid, "bad_input")
            sg = float(int(s_sg))
        else:
            if "." in s_sg[dot + 1:] or not (u.digits(s_sg[:dot]) and u.digits(s_sg[dot + 1:])) or len(s_sg[dot + 1:]) > 3:
                return u.inv(tid, "bad_input")
            sg = float(int(s_sg[:dot])) + float(int(s_sg[dot + 1:])) / (10.0 ** len(s_sg[dot + 1:]))
        if sg < 0.5 or sg > 15.0:
            return u.inv(tid, "bad_input")
        acfm, mu7, din, rg, ne, kdp = int(mp["acfm"]), int(mp["mu_e7"]), int(mp["d_in"]), int(mp["rho_g_gm3"]), int(mp["ne"]), int(mp["k_dp"])
        if acfm < 50 or acfm > 200000 or mu7 < 50 or mu7 > 1000 or din < 4 or din > 180 or rg < 200 or rg > 5000 or ne < 1 or ne > 12 or kdp < 4 or kdp > 30:
            return u.inv(tid, "bad_input")
        q = acfm * 0.00047194745
        D = din * 0.0254
        W = D / 4.0
        H = D / 2.0
        vi = q / (W * H)
        d50 = math.sqrt((9.0 * (mu7 * 1e-7) * W) / (2.0 * math.pi * ne * vi * (sg * 1000.0 - rg / 1000.0)))
        dp = 0.5 * (rg / 1000.0) * (vi ** 2) * (kdp * 0.5)
        return {
            "task_id": tid,
            "status": "valid",
            "inlet_v_cms": int(round(vi * 100.0)),
            "d50_um_x10": int(round(d50 * 1e7)),
            "dp_pa": int(round(dp)),
        }

    def fn_check_det(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["in_m3"], 1, 10**7)
        o = u.int_in(d["out_m3"], 0, 10**7)
        c = u.int_in(d["cap_m3"], 1, 10**7)
        p = u.int_in(d["peak_q"], 1, 100000)
        if any(v is None for v in (i, o, c, p)):
            return u.inv(tid, "bad_input")
        need = i - o if i > o else 0
        rem = c - need
        out = {"task_id": tid, "status": "valid"}
        out["req_stor"] = need
        out["free_m3"] = rem
        out["pond_ok"] = c >= need
        return out

    def fn_check_slp(tid, d, u):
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
        r = u.int_in(d["res_kn"], 1, 10**7)
        dr = u.int_in(d["drv_kn"], 1, 10**7)
        m = u.int_in(d["min_fs"], 100, 300)
        s = u.int_in(d["slices"], 5, 200)
        if any(v is None for v in (r, dr, m, s)):
            return u.inv(tid, "bad_input")
        val = rhe(r * 100, dr)
        res = {"task_id": tid, "status": "valid"}
        res["fs_x100"] = val
        res["fs_margin"] = val - m
        res["slope_ok"] = val >= m
        return res

    CHECK_FNS = {
        "mfg-cryo-tank-boiloff-bor-calc": fn_check_cry,
        "mfg-culvert-inlet-outlet-hwd": fn_check_clv,
        "mfg-cyclone-lapple-d50-cutsize": fn_check_cyc,
        "mfg-detention-pond-pulsorouting": fn_check_det,
        "mfg-slope-stability-bishop-fs": fn_check_slp,
    }
    return CHECK_FNS


def _init_b1():
    import math

    ROUTES = {
        "sol_ovh": "mfg-solar-overhang-shading-geom",
        "ftg_sh": "mfg-spread-footing-bearing-shear",
        "stw_prs": "mfg-stairwell-pressurization-cfm",
        "trz_br": "mfg-terzaghi-meyerhof-bearing",
        "psi_th": "mfg-thermal-bridge-psi-effective",
    }

    def fn_check_sol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["geom_spec"], 160)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            t = seg.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"lat", "win_mm", "gap_mm", "ovh_mm", "az_off", "season"} or mp["season"] not in ("summer", "equinox", "winter"):
            return u.inv(tid, "bad_input")
        if any(not u.digits(mp[k]) for k in ("lat", "win_mm", "gap_mm", "ovh_mm")):
            return u.inv(tid, "bad_input")
        azs = mp["az_off"]
        az_neg = azs.startswith("-")
        az_b = azs[1:] if az_neg else azs
        if not u.digits(az_b):
            return u.inv(tid, "bad_input")
        lat, win, gap, ovh, az = int(mp["lat"]), int(mp["win_mm"]), int(mp["gap_mm"]), int(mp["ovh_mm"]), (-int(az_b) if az_neg else int(az_b))
        if lat < 1 or lat > 65 or win < 200 or win > 10000 or gap < 0 or gap > 2000 or ovh < 50 or ovh > 5000 or az < -60 or az > 60:
            return u.inv(tid, "bad_input")
        dc = {"summer": 23.45, "equinox": 0.0, "winter": -23.45}[mp["season"]]
        a_deg = 90.0 - abs(lat - dc)
        if a_deg <= 1.0:
            return u.inv(tid, "bad_input")
        if az == 0:
            p_deg = a_deg
            pr = a_deg * math.pi / 180.0
        else:
            pr = math.atan2(math.tan(a_deg * math.pi / 180.0), math.cos(az * math.pi / 180.0))
            p_deg = pr * 180.0 / math.pi
        drp = ovh * math.tan(pr)
        eff = 0.0 if drp <= gap else (float(win) if (drp - gap) >= win else (drp - gap))
        return {
            "task_id": tid,
            "status": "valid",
            "alt_deg_x10": int(math.floor(a_deg * 10.0 + 0.5)),
            "prof_deg_x10": int(math.floor(p_deg * 10.0 + 0.5)),
            "eff_shd_mm": int(math.floor(eff + 0.5)),
            "shd_bps": int(math.floor(eff * 10000.0 / win + 0.5)),
        }

    def fn_check_ftg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["q_kpa"], 10, 5000)
        qa = u.int_in(d["qa_kpa"], 10, 5000)
        v = u.int_in(d["vu_kn"], 10, 50000)
        vc = u.int_in(d["phi_vc"], 10, 50000)
        if any(x is None for x in (q, qa, v, vc)):
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["bear_bps"] = rhe(q * 10000, qa)
        out["shear_bps"] = rhe(v * 10000, vc)
        out["ftg_ok"] = (qa >= q) and (vc >= v)
        return out

    def fn_check_stw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["shaft_spec"], 180)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            t = seg.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"floors", "fl_ft", "crack_sf2", "open_doors", "open_sf", "t_in_f", "t_out_f", "dp_e3"}:
            return u.inv(tid, "bad_input")
        if any(not u.digits(mp[k]) for k in ("floors", "fl_ft", "crack_sf2", "open_doors", "open_sf", "dp_e3")):
            return u.inv(tid, "bad_input")
        def s_int(s):
            if s.startswith("-"):
                return -int(s[1:]) if u.digits(s[1:]) else None
            return int(s) if u.digits(s) else None
        ti, to = s_int(mp["t_in_f"]), s_int(mp["t_out_f"])
        if ti is None or to is None:
            return u.inv(tid, "bad_input")
        fl, ff, ck, od, os_a, dp3 = int(mp["floors"]), int(mp["fl_ft"]), int(mp["crack_sf2"]), int(mp["open_doors"]), int(mp["open_sf"]), int(mp["dp_e3"])
        if fl < 2 or fl > 80 or ff < 8 or ff > 20 or ck < 5 or ck > 100 or od < 0 or od > 3 or od >= fl or os_a < 10 or os_a > 40 or ti < 40 or ti > 110 or to < -40 or to > 120 or dp3 < 50 or dp3 > 300:
            return u.inv(tid, "bad_input")
        H = fl * ff
        dpm = dp3 * 1e-3
        dps = 7.64 * H * abs(1.0 / (to + 459.67) - 1.0 / (ti + 459.67))
        dpt = dpm + dps
        qc = 2610.0 * ((fl - od) * ck * 0.01) * math.sqrt(dpm + 0.5 * dps)
        qo = 2610.0 * od * os_a * math.sqrt(dpm)
        return {
            "task_id": tid,
            "status": "valid",
            "shaft_ft": H,
            "dp_stack_e3": int(round(dps * 1000.0)),
            "dp_top_e3": int(round(dpt * 1000.0)),
            "closed_cfm": int(round(qc)),
            "total_cfm": int(round(qc + qo)),
            "door_force_ok": dpt <= 0.35,
        }

    def fn_check_trz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["soil_spec"], 180)
        if txt is None:
            return u.inv(tid, "bad_input")
        def pf(s):
            dot = s.find(".")
            if dot == -1:
                return float(int(s)) if u.digits(s) else None
            if "." in s[dot + 1:] or len(s[dot + 1:]) > 2 or not (u.digits(s[:dot]) and u.digits(s[dot + 1:])):
                return None
            return float(int(s[:dot])) + float(int(s[dot + 1:])) / (10.0 ** len(s[dot + 1:]))
        mp = {}
        for seg in txt.split(";"):
            t = seg.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"c_kpa", "phi", "gam", "gam_sat", "dw_m", "b_m", "l_m", "df_m", "fs_x10"} or not u.digits(mp["fs_x10"]):
            return u.inv(tid, "bad_input")
        vals = [pf(mp[k]) for k in ("c_kpa", "phi", "gam", "gam_sat", "dw_m", "b_m", "l_m", "df_m")]
        if any(x is None for x in vals):
            return u.inv(tid, "bad_input")
        c, phi, g, gs, dw, B, L, Df = vals
        fs = int(mp["fs_x10"])
        if c < 0 or c > 500 or phi < 0 or phi > 45 or g < 10 or g > 25 or gs < g or gs > 26 or dw < 0 or dw > 50 or B < 0.3 or B > 30 or L < B or L > 100 or Df < 0 or Df > 15 or fs < 15 or fs > 60:
            return u.inv(tid, "bad_input")
        rad = phi * math.pi / 180.0
        tphi = math.tan(rad)
        nq = math.exp(math.pi * tphi) * (math.tan(0.25 * math.pi + 0.5 * rad) ** 2)
        nc = 5.14 if phi == 0.0 else (nq - 1.0) / tphi
        ng = (nq - 1.0) * math.tan(1.4 * rad)
        bl = B / L
        gp = gs - 9.81
        q0 = g * dw + gp * (Df - dw) if dw <= Df else g * Df
        ge = gp if dw <= Df else (gp + (dw - Df) / B * (g - gp) if dw < Df + B else g)
        qu = c * nc * (1.0 + bl * nq / nc) + q0 * nq * (1.0 + bl * tphi) + 0.5 * ge * B * ng * (1.0 - 0.4 * bl)
        qa = qu * 10.0 / fs
        return {
            "task_id": tid,
            "status": "valid",
            "nc_x10": int(round(nc * 10.0)),
            "nq_x10": int(round(nq * 10.0)),
            "ng_x10": int(round(ng * 10.0)),
            "q_ult_kpa": int(round(qu)),
            "q_allow_kpa": int(round(qa)),
        }

    def fn_check_psi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        uw = u.int_in(d["u_wall"], 50, 5000)
        pa = u.int_in(d["psi_add"], 0, 2000)
        ul = u.int_in(d["u_lim"], 50, 5000)
        lm = u.int_in(d["len_m"], 1, 5000)
        if any(v is None for v in (uw, pa, ul, lm)):
            return u.inv(tid, "bad_input")
        tot = pa + uw
        diff = ul - tot
        res = {"task_id": tid, "status": "valid"}
        res["u_eff"] = tot
        res["u_margin"] = diff
        res["code_ok"] = tot <= ul
        return res

    CHECK_FNS = {
        "mfg-solar-overhang-shading-geom": fn_check_sol,
        "mfg-spread-footing-bearing-shear": fn_check_ftg,
        "mfg-stairwell-pressurization-cfm": fn_check_stw,
        "mfg-terzaghi-meyerhof-bearing": fn_check_trz,
        "mfg-thermal-bridge-psi-effective": fn_check_psi,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "tmb_sw": "mfg-timber-shearwall-holdown",
        "str_sp": "onet-130-prepare-regarding-design-structure-specifications",
        "cnt_dc": "onet-134-prepare-contract-documents-building-contractors",
        "om_man": "onet-140-prepare-operating-maintenance-manuals-studies",
        "det_dr": "onet-1447-develop-detailed-design-drawings-specifications",
    }

    def fn_check_tmb(tid, d, u):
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
        v = u.int_in(d["v_kn"], 1, 5000)
        h = u.int_in(d["h_mm"], 1000, 10000)
        l = u.int_in(d["l_mm"], 500, 20000)
        c = u.int_in(d["cap_kn"], 1, 5000)
        if any(x is None for x in (v, h, l, c)):
            return u.inv(tid, "bad_input")
        tens = rhe(h * v, l)
        diff = c - tens
        res = {"task_id": tid, "status": "valid"}
        res["hold_kn"] = tens
        res["margin_kn"] = diff
        res["hd_ok"] = c >= tens
        return res

    def fn_check_str(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sects"], 1, 500)
        dn = u.int_in(d["done_s"], 0, 500)
        r = u.int_in(d["revs"], 0, 5000)
        rf = u.int_in(d["open_rfi"], 0, 500)
        if any(v is None for v in (s, dn, r, rf)) or dn > s:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["done_bps"] = rhe(dn * 10000, s)
        out["rem_sects"] = s - dn
        out["spec_ready"] = (dn == s) and (rf == 0)
        return out

    def fn_check_cnt(tid, d, u):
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
        dc = u.int_in(d["docs"], 1, 5000)
        s = u.int_in(d["signed"], 0, 5000)
        a = u.int_in(d["addenda"], 0, 500)
        g = u.int_in(d["gaps"], 0, 5000)
        if any(v is None for v in (dc, s, a, g)) or s > dc:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["sign_bps"] = rhe(s * 10000, dc)
        res["unsigned"] = dc - s
        res["bid_ready"] = (s == dc) and (g == 0)
        return res

    def fn_check_omm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["assets"], 1, 5000)
        m = u.int_in(d["manuals"], 0, 5000)
        p = u.int_in(d["pages"], 1, 200000)
        e = u.int_in(d["errs"], 0, 5000)
        if any(v is None for v in (a, m, p, e)) or m > a:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["cov_bps"] = rhe(m * 10000, a)
        out["missing_m"] = a - m
        out["om_ready"] = (m == a) and (e == 0)
        return out

    def fn_check_ddr(tid, d, u):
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
        s = u.int_in(d["sheets"], 1, 5000)
        i = u.int_in(d["issued"], 0, 5000)
        c = u.int_in(d["clashes"], 0, 5000)
        h = u.int_in(d["hrs_rem"], 0, 50000)
        if any(v is None for v in (s, i, c, h)) or i > s:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["iss_bps"] = rhe(i * 10000, s)
        res["rem_sh"] = s - i
        res["set_ready"] = (i == s) and (c == 0)
        return res

    CHECK_FNS = {
        "mfg-timber-shearwall-holdown": fn_check_tmb,
        "onet-130-prepare-regarding-design-structure-specifications": fn_check_str,
        "onet-134-prepare-contract-documents-building-contractors": fn_check_cnt,
        "onet-140-prepare-operating-maintenance-manuals-studies": fn_check_omm,
        "onet-1447-develop-detailed-design-drawings-specifications": fn_check_ddr,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "rev_sk": "onet-1449-review-analyze-specifications-sketches-drawings",
        "mth_fm": "onet-1450-compute-mathematical-formulas-develop-design",
        "blu_sc": "onet-1453-design-scale-full-size-blueprints",
        "geo_ds": "onet-16290-distribute-compiled-geodetic-data-government",
        "geo_vr": "onet-16292-verify-mathematical-correctness-newly-collected",
    }

    def fn_check_rsk(tid, d, u):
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
        i = u.int_in(d["items"], 1, 50000)
        c = u.int_in(d["checked"], 0, 50000)
        df = u.int_in(d["defects"], 0, 50000)
        cr = u.int_in(d["crit_n"], 0, 50000)
        if any(v is None for v in (i, c, df, cr)) or c > i or cr > df:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["chk_bps"] = rhe(c * 10000, i)
        res["unchk_n"] = i - c
        res["rev_ok"] = (c == i) and (cr == 0)
        return res

    def fn_check_mth(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["force_n"], 1, 100000)
        a = u.int_in(d["arm_mm"], 10, 50000)
        c = u.int_in(d["cap_nm"], 1, 10**7)
        s = u.int_in(d["sf_x10"], 10, 100)
        if any(v is None for v in (f, a, c, s)):
            return u.inv(tid, "bad_input")
        m = rhe(a * f, 1000)
        lim = rhe(c * 10, s)
        out = {"task_id": tid, "status": "valid"}
        out["mom_nm"] = m
        out["allow_nm"] = lim
        out["des_ok"] = lim >= m
        return out

    def fn_check_blu(tid, d, u):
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
        p = u.int_in(d["part_mm"], 10, 10**6)
        s = u.int_in(d["scale_n"], 1, 500)
        pl = u.int_in(d["plot_mm"], 50, 5000)
        v = u.int_in(d["views"], 1, 32)
        if any(x is None for x in (p, s, pl, v)):
            return u.inv(tid, "bad_input")
        dw = rhe(p, s)
        res = {"task_id": tid, "status": "valid"}
        res["draw_mm"] = dw
        res["margin_mm"] = pl - dw
        res["fits_plot"] = pl >= dw
        return res

    def fn_check_gds(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pkgs"], 1, 5000)
        s = u.int_in(d["sent_n"], 0, 5000)
        a = u.int_in(d["ack_n"], 0, 5000)
        e = u.int_in(d["err_n"], 0, 5000)
        if any(v is None for v in (p, s, a, e)) or s > p or a > s:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["ack_bps"] = rhe(a * 10000, p)
        out["pending_n"] = p - a
        out["dist_ok"] = (a == p) and (e == 0)
        return out

    def fn_check_gvr(tid, d, u):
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
        p = u.int_in(d["pts_n"], 1, 50000)
        ok = u.int_in(d["pass_n"], 0, 50000)
        r = u.int_in(d["rms_mm"], 0, 5000)
        m = u.int_in(d["max_mm"], 1, 5000)
        if any(v is None for v in (p, ok, r, m)) or ok > p:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rhe(ok * 10000, p)
        res["rms_margin"] = m - r
        res["geo_ok"] = (ok == p) and (r <= m)
        return res

    CHECK_FNS = {
        "onet-1449-review-analyze-specifications-sketches-drawings": fn_check_rsk,
        "onet-1450-compute-mathematical-formulas-develop-design": fn_check_mth,
        "onet-1453-design-scale-full-size-blueprints": fn_check_blu,
        "onet-16290-distribute-compiled-geodetic-data-government": fn_check_gds,
        "onet-16292-verify-mathematical-correctness-newly-collected": fn_check_gvr,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Cryogenic LN2/LOX/LH2 tank geometry, MLI U-value & h_fg to %/day boil-off": "mfg-cryo-tank-boiloff-bor-calc",
  "Culvert barrel size, length, slope, Ke & tailwater to FHWA HW/D headwater": "mfg-culvert-inlet-outlet-hwd",
  "Gas dust stream ACFM, viscosity, particle SG & cyclone D to Lapple d50 & dP": "mfg-cyclone-lapple-d50-cutsize",
  "Pond stage-storage table + orifice/weir outlet + inflow to Modified Puls route": "mfg-detention-pond-pulsorouting",
  "Slope slice geometry (W, b, alpha, c', phi', u) to Ordinary/Bishop FS": "mfg-slope-stability-bishop-fs",
  "Site latitude, window height, azimuth & overhang depth to solstice shade %": "mfg-solar-overhang-shading-geom",
  "Column P/Mx/My + soil q_allow & footing LxBxT to bearing, shear & flexural QA": "mfg-spread-footing-bearing-shear",
  "High-rise stair shaft doors, crack leakage area & stack temp to fan CFM": "mfg-stairwell-pressurization-cfm",
  "Soil c', phi', gamma, water-table depth & footing B/L/Df to q_ult & q_allow": "mfg-terzaghi-meyerhof-bearing",
  "Wall/slab assembly clear-field R + slab-edge/balcony psi-values to U_eff": "mfg-thermal-bridge-psi-effective",
  "Wood-frame shear-wall line loads + aspect ratio to SDPWS unit shear & hold-down": "mfg-timber-shearwall-holdown",
  "Prepare information regarding design, structure specifications, materials, color, equipment, estimated costs": "onet-130-prepare-regarding-design-structure-specifications",
  "Prepare contract documents for building contractors": "onet-134-prepare-contract-documents-building-contractors",
  "Prepare operating and maintenance manuals, studies, or reports": "onet-140-prepare-operating-maintenance-manuals-studies",
  "Develop detailed design drawings and specifications for mechanical equipment, dies, tools, and controls": "onet-1447-develop-detailed-design-drawings-specifications",
  "Review and analyze specifications, sketches, drawings, ideas": "onet-1449-review-analyze-specifications-sketches-drawings",
  "Compute mathematical formulas to develop and design detailed specifications for components or machinery": "onet-1450-compute-mathematical-formulas-develop-design",
  "Design scale or full-size blueprints of specialty items": "onet-1453-design-scale-full-size-blueprints",
  "Distribute compiled geodetic data to government agencies or the general public": "onet-16290-distribute-compiled-geodetic-data-government",
  "Verify the mathematical correctness of newly collected survey data": "onet-16292-verify-mathematical-correctness-newly-collected"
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
