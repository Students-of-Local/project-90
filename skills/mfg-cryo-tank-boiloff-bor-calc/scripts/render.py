#!/usr/bin/env python3
"""Deterministic renderer for mfg-cryo-tank-boiloff-bor-calc."""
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

    def fn_render_cry(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = d["fluid"]
        raw = u.str_id(d["tank_spec"], 160)
        props = {"LN2": (77.4, 808.0, 199.1), "LOX": (90.2, 1141.0, 213.0), "LH2": (20.3, 70.8, 446.0)}
        if type(fl) is not str or fl not in props or raw is None:
            return u.inv(tid, "bad_input")

        def _pf(s):
            s = s.strip()
            if not s:
                return None
            if "." in s:
                a, b = s.split(".", 1)
                if not (u.digits(a) and u.digits(b)) or len(b) > 3:
                    return None
                return int(a) + int(b) / (10.0 ** len(b))
            return float(int(s)) if u.digits(s) else None

        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"shape", "d_m", "len_m", "u_mw", "t_amb_k", "fill_pct"}:
            return u.inv(tid, "bad_input")
        shp = kv["shape"]
        if shp not in ("sphere", "cyl"):
            return u.inv(tid, "bad_input")
        dm, lm = _pf(kv["d_m"]), _pf(kv["len_m"])
        if dm is None or lm is None or any(not u.digits(kv[k]) for k in ("u_mw", "t_amb_k", "fill_pct")):
            return u.inv(tid, "bad_input")
        umw, tamb, fpct = int(kv["u_mw"]), int(kv["t_amb_k"]), int(kv["fill_pct"])
        t_boil, rho, h_fg = props[fl]
        if not (0.5 <= dm <= 30.0 and 0.0 <= lm <= 60.0 and 1 <= umw <= 5000 and t_boil + 10.0 <= tamb <= 400 and 10 <= fpct <= 98):
            return u.inv(tid, "bad_input")
        if shp == "sphere":
            if lm != 0.0:
                return u.inv(tid, "bad_input")
            area = math.pi * dm * dm
            vol = (math.pi / 6.0) * (dm ** 3)
        else:
            if lm <= 0.0:
                return u.inv(tid, "bad_input")
            area = math.pi * dm * lm + math.pi * dm * dm
            vol = (math.pi / 4.0) * dm * dm * lm + (math.pi / 6.0) * (dm ** 3)
        mass_kg = vol * (fpct / 100.0) * rho
        q_w = (umw / 1000.0) * area * (tamb - t_boil)
        boil_kg_day = q_w * 86400.0 / (h_fg * 1000.0)
        bor_bps = int(round((boil_kg_day / mass_kg) * 10000.0))
        out = {
            "task_id": tid,
            "status": "valid",
            "fluid": fl,
            "area_dm2": int(round(area * 100.0)),
            "liq_mass_kg": int(round(mass_kg)),
            "heat_leak_mw": int(round(q_w * 1000.0)),
            "boiloff_g_day": int(round(boil_kg_day * 1000.0)),
            "bor_bps": bor_bps,
        }
        return out

    def fn_render_clv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hw = u.int_in(d["hw_mm"], 100, 20000)
        dm = u.int_in(d["dia_mm"], 100, 10000)
        mr = u.int_in(d["max_rat"], 50, 500)
        ql = u.int_in(d["q_lps"], 1, 500000)
        if None in (hw, dm, mr, ql):
            return u.inv(tid, "bad_input")
        rt = u.div_he(hw * 100, dm)
        return {
            "task_id": tid,
            "status": "valid",
            "hwd_x100": rt,
            "submerged": hw > dm,
            "culv_ok": rt <= mr,
        }

    def fn_render_cyc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cyclone_spec"], 160)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _pf(s):
            s = s.strip()
            if not s:
                return None
            if "." in s:
                a, b = s.split(".", 1)
                if not (u.digits(a) and u.digits(b)) or len(b) > 3:
                    return None
                return int(a) + int(b) / (10.0 ** len(b))
            return float(int(s)) if u.digits(s) else None

        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"acfm", "mu_e7", "sg", "d_in", "rho_g_gm3", "ne", "k_dp"}:
            return u.inv(tid, "bad_input")
        if any(not u.digits(kv[k]) for k in ("acfm", "mu_e7", "d_in", "rho_g_gm3", "ne", "k_dp")):
            return u.inv(tid, "bad_input")
        sg = _pf(kv["sg"])
        if sg is None or not (0.5 <= sg <= 15.0):
            return u.inv(tid, "bad_input")
        acfm = int(kv["acfm"])
        mu_e7 = int(kv["mu_e7"])
        d_in = int(kv["d_in"])
        rho_gm3 = int(kv["rho_g_gm3"])
        ne = int(kv["ne"])
        k_dp = int(kv["k_dp"])
        if not (50 <= acfm <= 200000 and 50 <= mu_e7 <= 1000 and 4 <= d_in <= 180 and 200 <= rho_gm3 <= 5000 and 1 <= ne <= 12 and 4 <= k_dp <= 30):
            return u.inv(tid, "bad_input")
        q_m3s = acfm * 0.00047194745
        d_m = d_in * 0.0254
        w_m = d_m * 0.25
        h_m = d_m * 0.5
        vi = q_m3s / (w_m * h_m)
        mu = mu_e7 * 1e-7
        rho_g = rho_gm3 / 1000.0
        rho_p = sg * 1000.0
        d50_m = math.sqrt((9.0 * mu * w_m) / (2.0 * math.pi * ne * vi * (rho_p - rho_g)))
        nh = k_dp * (w_m * h_m) / ((0.5 * d_m) ** 2)
        dp_pa = 0.5 * rho_g * vi * vi * nh
        out = {
            "task_id": tid,
            "status": "valid",
            "inlet_v_cms": int(round(vi * 100.0)),
            "d50_um_x10": int(round(d50_m * 1e7)),
            "dp_pa": int(round(dp_pa)),
        }
        return out

    def fn_render_det(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        im = u.int_in(d["in_m3"], 1, 10**7)
        om = u.int_in(d["out_m3"], 0, 10**7)
        cm = u.int_in(d["cap_m3"], 1, 10**7)
        pq = u.int_in(d["peak_q"], 1, 100000)
        if None in (im, om, cm, pq):
            return u.inv(tid, "bad_input")
        st = max(0, im - om)
        fr = cm - st
        return {
            "task_id": tid,
            "status": "valid",
            "req_stor": st,
            "free_m3": fr,
            "pond_ok": fr >= 0,
        }

    def fn_render_slp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rk = u.int_in(d["res_kn"], 1, 10**7)
        dk = u.int_in(d["drv_kn"], 1, 10**7)
        mf = u.int_in(d["min_fs"], 100, 300)
        sl = u.int_in(d["slices"], 5, 200)
        if None in (rk, dk, mf, sl):
            return u.inv(tid, "bad_input")
        fs = u.div_he(rk * 100, dk)
        return {
            "task_id": tid,
            "status": "valid",
            "fs_x100": fs,
            "fs_margin": fs - mf,
            "slope_ok": fs >= mf,
        }

    RENDER_FNS = {
        "mfg-cryo-tank-boiloff-bor-calc": fn_render_cry,
        "mfg-culvert-inlet-outlet-hwd": fn_render_clv,
        "mfg-cyclone-lapple-d50-cutsize": fn_render_cyc,
        "mfg-detention-pond-pulsorouting": fn_render_det,
        "mfg-slope-stability-bishop-fs": fn_render_slp,
    }
    return RENDER_FNS


def _init_b1():
    import math

    ROUTES = {
        "sol_ovh": "mfg-solar-overhang-shading-geom",
        "ftg_sh": "mfg-spread-footing-bearing-shear",
        "stw_prs": "mfg-stairwell-pressurization-cfm",
        "trz_br": "mfg-terzaghi-meyerhof-bearing",
        "psi_th": "mfg-thermal-bridge-psi-effective",
    }

    def fn_render_sol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["geom_spec"], 160)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"lat", "win_mm", "gap_mm", "ovh_mm", "az_off", "season"}:
            return u.inv(tid, "bad_input")
        if kv["season"] not in ("summer", "equinox", "winter"):
            return u.inv(tid, "bad_input")

        def _pi(s, allow_neg=False):
            if allow_neg and s.startswith("-"):
                return -int(s[1:]) if u.digits(s[1:]) else None
            return int(s) if u.digits(s) else None

        lat = _pi(kv["lat"])
        win = _pi(kv["win_mm"])
        gap = _pi(kv["gap_mm"])
        ovh = _pi(kv["ovh_mm"])
        az = _pi(kv["az_off"], True)
        if None in (lat, win, gap, ovh, az):
            return u.inv(tid, "bad_input")
        if not (1 <= lat <= 65 and 200 <= win <= 10000 and 0 <= gap <= 2000 and 50 <= ovh <= 5000 and -60 <= az <= 60):
            return u.inv(tid, "bad_input")
        decl = 23.45 if kv["season"] == "summer" else (-23.45 if kv["season"] == "winter" else 0.0)
        alt = 90.0 - abs(float(lat) - decl)
        if alt <= 1.0:
            return u.inv(tid, "bad_input")
        if az == 0:
            prof_deg = alt
            prof_rad = math.radians(alt)
        else:
            prof_rad = math.atan(math.tan(math.radians(alt)) / math.cos(math.radians(az)))
            prof_deg = math.degrees(prof_rad)
        drop = ovh * math.tan(prof_rad)
        shd = max(0.0, min(float(win), drop - gap))
        out = {
            "task_id": tid,
            "status": "valid",
            "alt_deg_x10": int(math.floor(alt * 10.0 + 0.5)),
            "prof_deg_x10": int(math.floor(prof_deg * 10.0 + 0.5)),
            "eff_shd_mm": int(math.floor(shd + 0.5)),
            "shd_bps": int(math.floor(shd * 10000.0 / float(win) + 0.5)),
        }
        return out

    def fn_render_ftg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qk = u.int_in(d["q_kpa"], 10, 5000)
        qa = u.int_in(d["qa_kpa"], 10, 5000)
        vu = u.int_in(d["vu_kn"], 10, 50000)
        vc = u.int_in(d["phi_vc"], 10, 50000)
        if None in (qk, qa, vu, vc):
            return u.inv(tid, "bad_input")
        bbps = u.div_he(qk * 10000, qa)
        sbps = u.div_he(vu * 10000, vc)
        return {
            "task_id": tid,
            "status": "valid",
            "bear_bps": bbps,
            "shear_bps": sbps,
            "ftg_ok": qk <= qa and vu <= vc,
        }

    def fn_render_stw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["shaft_spec"], 180)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"floors", "fl_ft", "crack_sf2", "open_doors", "open_sf", "t_in_f", "t_out_f", "dp_e3"}:
            return u.inv(tid, "bad_input")

        def _pi(s, allow_neg=False):
            if allow_neg and s.startswith("-"):
                return -int(s[1:]) if u.digits(s[1:]) else None
            return int(s) if u.digits(s) else None

        fl = _pi(kv["floors"])
        ff = _pi(kv["fl_ft"])
        ck = _pi(kv["crack_sf2"])
        od = _pi(kv["open_doors"])
        os_v = _pi(kv["open_sf"])
        ti = _pi(kv["t_in_f"], True)
        to = _pi(kv["t_out_f"], True)
        dp3 = _pi(kv["dp_e3"])
        if None in (fl, ff, ck, od, os_v, ti, to, dp3):
            return u.inv(tid, "bad_input")
        if not (2 <= fl <= 80 and 8 <= ff <= 20 and 5 <= ck <= 100 and 0 <= od <= 3 and od < fl and 10 <= os_v <= 40 and 40 <= ti <= 110 and -40 <= to <= 120 and 50 <= dp3 <= 300):
            return u.inv(tid, "bad_input")
        h_ft = fl * ff
        dp_min = dp3 / 1000.0
        dp_stack = 7.64 * h_ft * abs(1.0 / (to + 459.67) - 1.0 / (ti + 459.67))
        dp_top = dp_min + dp_stack
        dp_avg = dp_min + 0.5 * dp_stack
        a_closed = (fl - od) * (ck / 100.0)
        q_closed = 2610.0 * a_closed * math.sqrt(dp_avg)
        q_open = 2610.0 * (od * os_v) * math.sqrt(dp_min)
        out = {
            "task_id": tid,
            "status": "valid",
            "shaft_ft": h_ft,
            "dp_stack_e3": int(round(dp_stack * 1000.0)),
            "dp_top_e3": int(round(dp_top * 1000.0)),
            "closed_cfm": int(round(q_closed)),
            "total_cfm": int(round(q_closed + q_open)),
            "door_force_ok": dp_top <= 0.35,
        }
        return out

    def fn_render_trz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["soil_spec"], 180)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _pf(s):
            s = s.strip()
            if not s:
                return None
            if "." in s:
                a, b = s.split(".", 1)
                if not (u.digits(a) and u.digits(b)) or len(b) > 2:
                    return None
                return int(a) + int(b) / (10.0 ** len(b))
            return float(int(s)) if u.digits(s) else None

        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"c_kpa", "phi", "gam", "gam_sat", "dw_m", "b_m", "l_m", "df_m", "fs_x10"}:
            return u.inv(tid, "bad_input")
        c = _pf(kv["c_kpa"])
        phi = _pf(kv["phi"])
        gam = _pf(kv["gam"])
        gsat = _pf(kv["gam_sat"])
        dw = _pf(kv["dw_m"])
        B = _pf(kv["b_m"])
        L = _pf(kv["l_m"])
        Df = _pf(kv["df_m"])
        if None in (c, phi, gam, gsat, dw, B, L, Df) or not u.digits(kv["fs_x10"]):
            return u.inv(tid, "bad_input")
        fs10 = int(kv["fs_x10"])
        if not (0.0 <= c <= 500.0 and 0.0 <= phi <= 45.0 and 10.0 <= gam <= 25.0 and gam <= gsat <= 26.0 and 0.0 <= dw <= 50.0 and 0.3 <= B <= 30.0 and B <= L <= 100.0 and 0.0 <= Df <= 15.0 and 15 <= fs10 <= 60):
            return u.inv(tid, "bad_input")
        pr = math.radians(phi)
        nq = math.exp(math.pi * math.tan(pr)) * (math.tan(math.pi / 4.0 + pr / 2.0) ** 2)
        nc = 5.14 if phi == 0.0 else ((nq - 1.0) / math.tan(pr))
        ng = (nq - 1.0) * math.tan(1.4 * pr)
        sc = 1.0 + (B / L) * (nq / nc)
        sq = 1.0 + (B / L) * math.tan(pr)
        sg = 1.0 - 0.4 * (B / L)
        gsub = gsat - 9.81
        q_eff = (gam * dw + gsub * (Df - dw)) if dw <= Df else (gam * Df)
        if dw <= Df:
            geff = gsub
        elif dw < Df + B:
            geff = gsub + ((dw - Df) / B) * (gam - gsub)
        else:
            geff = gam
        q_ult = c * nc * sc + q_eff * nq * sq + 0.5 * geff * B * ng * sg
        q_all = q_ult / (fs10 / 10.0)
        out = {
            "task_id": tid,
            "status": "valid",
            "nc_x10": int(round(nc * 10.0)),
            "nq_x10": int(round(nq * 10.0)),
            "ng_x10": int(round(ng * 10.0)),
            "q_ult_kpa": int(round(q_ult)),
            "q_allow_kpa": int(round(q_all)),
        }
        return out

    def fn_render_psi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uw = u.int_in(d["u_wall"], 50, 5000)
        pa = u.int_in(d["psi_add"], 0, 2000)
        ul = u.int_in(d["u_lim"], 50, 5000)
        lm = u.int_in(d["len_m"], 1, 5000)
        if None in (uw, pa, ul, lm):
            return u.inv(tid, "bad_input")
        ue = uw + pa
        mg = ul - ue
        return {
            "task_id": tid,
            "status": "valid",
            "u_eff": ue,
            "u_margin": mg,
            "code_ok": mg >= 0,
        }

    RENDER_FNS = {
        "mfg-solar-overhang-shading-geom": fn_render_sol,
        "mfg-spread-footing-bearing-shear": fn_render_ftg,
        "mfg-stairwell-pressurization-cfm": fn_render_stw,
        "mfg-terzaghi-meyerhof-bearing": fn_render_trz,
        "mfg-thermal-bridge-psi-effective": fn_render_psi,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "tmb_sw": "mfg-timber-shearwall-holdown",
        "str_sp": "onet-130-prepare-regarding-design-structure-specifications",
        "cnt_dc": "onet-134-prepare-contract-documents-building-contractors",
        "om_man": "onet-140-prepare-operating-maintenance-manuals-studies",
        "det_dr": "onet-1447-develop-detailed-design-drawings-specifications",
    }

    def fn_render_tmb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vk = u.int_in(d["v_kn"], 1, 5000)
        hm = u.int_in(d["h_mm"], 1000, 10000)
        lm = u.int_in(d["l_mm"], 500, 20000)
        ck = u.int_in(d["cap_kn"], 1, 5000)
        if None in (vk, hm, lm, ck):
            return u.inv(tid, "bad_input")
        td = u.div_he(vk * hm, lm)
        mg = ck - td
        return {
            "task_id": tid,
            "status": "valid",
            "hold_kn": td,
            "margin_kn": mg,
            "hd_ok": mg >= 0,
        }

    def fn_render_str(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sects"], 1, 500)
        dn = u.int_in(d["done_s"], 0, 500)
        rv = u.int_in(d["revs"], 0, 5000)
        rf = u.int_in(d["open_rfi"], 0, 500)
        if None in (sc, dn, rv, rf) or dn > sc:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dn * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "done_bps": dbps,
            "rem_sects": sc - dn,
            "spec_ready": dn == sc and rf == 0,
        }

    def fn_render_cnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs"], 1, 5000)
        sg = u.int_in(d["signed"], 0, 5000)
        ad = u.int_in(d["addenda"], 0, 500)
        gp = u.int_in(d["gaps"], 0, 5000)
        if None in (dc, sg, ad, gp) or sg > dc:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sg * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "sign_bps": sbps,
            "unsigned": dc - sg,
            "bid_ready": sg == dc and gp == 0,
        }

    def fn_render_omm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        as_n = u.int_in(d["assets"], 1, 5000)
        mn = u.int_in(d["manuals"], 0, 5000)
        pg = u.int_in(d["pages"], 1, 200000)
        er = u.int_in(d["errs"], 0, 5000)
        if None in (as_n, mn, pg, er) or mn > as_n:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mn * 10000, as_n)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": mbps,
            "missing_m": as_n - mn,
            "om_ready": mn == as_n and er == 0,
        }

    def fn_render_ddr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["sheets"], 1, 5000)
        is_n = u.int_in(d["issued"], 0, 5000)
        cl = u.int_in(d["clashes"], 0, 5000)
        hr = u.int_in(d["hrs_rem"], 0, 50000)
        if None in (sh, is_n, cl, hr) or is_n > sh:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(is_n * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "iss_bps": ibps,
            "rem_sh": sh - is_n,
            "set_ready": is_n == sh and cl == 0,
        }

    RENDER_FNS = {
        "mfg-timber-shearwall-holdown": fn_render_tmb,
        "onet-130-prepare-regarding-design-structure-specifications": fn_render_str,
        "onet-134-prepare-contract-documents-building-contractors": fn_render_cnt,
        "onet-140-prepare-operating-maintenance-manuals-studies": fn_render_omm,
        "onet-1447-develop-detailed-design-drawings-specifications": fn_render_ddr,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "rev_sk": "onet-1449-review-analyze-specifications-sketches-drawings",
        "mth_fm": "onet-1450-compute-mathematical-formulas-develop-design",
        "blu_sc": "onet-1453-design-scale-full-size-blueprints",
        "geo_ds": "onet-16290-distribute-compiled-geodetic-data-government",
        "geo_vr": "onet-16292-verify-mathematical-correctness-newly-collected",
    }

    def fn_render_rsk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 50000)
        ck = u.int_in(d["checked"], 0, 50000)
        df = u.int_in(d["defects"], 0, 50000)
        cr = u.int_in(d["crit_n"], 0, 50000)
        if None in (it, ck, df, cr) or ck > it or cr > df:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ck * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_bps": cbps,
            "unchk_n": it - ck,
            "rev_ok": ck == it and cr == 0,
        }

    def fn_render_mth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["force_n"], 1, 100000)
        am = u.int_in(d["arm_mm"], 10, 50000)
        cn = u.int_in(d["cap_nm"], 1, 10**7)
        sf = u.int_in(d["sf_x10"], 10, 100)
        if None in (fn, am, cn, sf):
            return u.inv(tid, "bad_input")
        mo = u.div_he(fn * am, 1000)
        al = u.div_he(cn * 10, sf)
        return {
            "task_id": tid,
            "status": "valid",
            "mom_nm": mo,
            "allow_nm": al,
            "des_ok": mo <= al,
        }

    def fn_render_blu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pm = u.int_in(d["part_mm"], 10, 10**6)
        sn = u.int_in(d["scale_n"], 1, 500)
        pl = u.int_in(d["plot_mm"], 50, 5000)
        vw = u.int_in(d["views"], 1, 32)
        if None in (pm, sn, pl, vw):
            return u.inv(tid, "bad_input")
        dm = u.div_he(pm, sn)
        mg = pl - dm
        return {
            "task_id": tid,
            "status": "valid",
            "draw_mm": dm,
            "margin_mm": mg,
            "fits_plot": mg >= 0,
        }

    def fn_render_gds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["pkgs"], 1, 5000)
        sn = u.int_in(d["sent_n"], 0, 5000)
        ak = u.int_in(d["ack_n"], 0, 5000)
        er = u.int_in(d["err_n"], 0, 5000)
        if None in (pk, sn, ak, er) or sn > pk or ak > sn:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ak * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "ack_bps": abps,
            "pending_n": pk - ak,
            "dist_ok": ak == pk and er == 0,
        }

    def fn_render_gvr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pts_n"], 1, 50000)
        ps = u.int_in(d["pass_n"], 0, 50000)
        rm = u.int_in(d["rms_mm"], 0, 5000)
        mx = u.int_in(d["max_mm"], 1, 5000)
        if None in (pt, ps, rm, mx) or ps > pt:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ps * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "rms_margin": mx - rm,
            "geo_ok": ps == pt and rm <= mx,
        }

    RENDER_FNS = {
        "onet-1449-review-analyze-specifications-sketches-drawings": fn_render_rsk,
        "onet-1450-compute-mathematical-formulas-develop-design": fn_render_mth,
        "onet-1453-design-scale-full-size-blueprints": fn_render_blu,
        "onet-16290-distribute-compiled-geodetic-data-government": fn_render_gds,
        "onet-16292-verify-mathematical-correctness-newly-collected": fn_render_gvr,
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
