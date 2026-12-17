#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-2d-truss-joints-equilibrium."""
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
  "mfg-2d-truss-joints-equilibrium": "mfg-2d-truss-joints-equilibrium",
  "mfg-3phase-pu-pf-kvar-cap-bank": "mfg-3phase-pu-pf-kvar-cap-bank",
  "mfg-aashto-flexible-pavement-sn": "mfg-aashto-flexible-pavement-sn",
  "mfg-aci318-column-pm-interact": "mfg-aci318-column-pm-interact",
  "mfg-aci318-punching-shear-slab": "mfg-aci318-punching-shear-slab",
  "mfg-ashrae621-multizone-vrp": "mfg-ashrae621-multizone-vrp",
  "mfg-ashrae901-appg-pci-tieout": "mfg-ashrae901-appg-pci-tieout",
  "mfg-asme-b313-pipe-wall-loop": "mfg-asme-b313-pipe-wall-loop",
  "mfg-asme-pcc1-flange-bolt-torque": "mfg-asme-pcc1-flange-bolt-torque",
  "mfg-asme-viii-vessel-shell-head": "mfg-asme-viii-vessel-shell-head",
  "mfg-belt-chain-drive-center-sf": "mfg-belt-chain-drive-center-sf",
  "mfg-bess-peak-shaving-dispatch": "mfg-bess-peak-shaving-dispatch",
  "mfg-bim-lod-parameter-audit": "mfg-bim-lod-parameter-audit",
  "mfg-bioretention-permeable-draw": "mfg-bioretention-permeable-draw",
  "mfg-boma-office-ru-load-calc": "mfg-boma-office-ru-load-calc",
  "mfg-cobie-fm-handover-fk-qa": "mfg-cobie-fm-handover-fk-qa",
  "mfg-composite-deck-beam-studs": "mfg-composite-deck-beam-studs",
  "mfg-compressor-multistage-tdis": "mfg-compressor-multistage-tdis",
  "mfg-control-valve-cv-cavitation": "mfg-control-valve-cv-cavitation",
  "mfg-cooling-tower-makeup-evap": "mfg-cooling-tower-makeup-evap"
}
REQ_FIELDS = {
  "mfg-2d-truss-joints-equilibrium": [
    "panels",
    "span_ft",
    "height_ft",
    "load_kips"
  ],
  "mfg-3phase-pu-pf-kvar-cap-bank": [
    "base_kva",
    "kv",
    "z_ohm_mohm",
    "load_kw",
    "pf_pct"
  ],
  "mfg-aashto-flexible-pavement-sn": [
    "w18",
    "mr_psi",
    "z_r_bp",
    "delta_psi_x10",
    "hma_in",
    "base_in"
  ],
  "mfg-aci318-column-pm-interact": [
    "b_in",
    "h_in",
    "fc_psi",
    "fy_psi",
    "bars",
    "bar_area_x100",
    "tie_spacing_x10",
    "is_spiral",
    "pu_kips",
    "mu_kipft"
  ],
  "mfg-aci318-punching-shear-slab": [
    "c1_in",
    "c2_in",
    "d_in",
    "fc_psi",
    "vu_kips",
    "col_pos"
  ],
  "mfg-ashrae621-multizone-vrp": [
    "rp",
    "pz",
    "ra",
    "az",
    "ez",
    "vpz",
    "vps"
  ],
  "mfg-ashrae901-appg-pci-tieout": [
    "br",
    "bu",
    "pr",
    "pu",
    "tp"
  ],
  "mfg-asme-b313-pipe-wall-loop": [
    "p",
    "d",
    "s",
    "eq",
    "w",
    "y",
    "ca",
    "tw",
    "em",
    "de",
    "sa"
  ],
  "mfg-asme-pcc1-flange-bolt-torque": [
    "cls",
    "p",
    "g",
    "b",
    "m",
    "y",
    "n",
    "db",
    "sy",
    "k",
    "tp"
  ],
  "mfg-asme-viii-vessel-shell-head": [
    "d",
    "p",
    "s",
    "e",
    "ca",
    "mawp"
  ],
  "mfg-belt-chain-drive-center-sf": [
    "kind",
    "d_mm",
    "D_mm",
    "c_mm",
    "rpm",
    "hp",
    "service"
  ],
  "mfg-bess-peak-shaving-dispatch": [
    "kwh",
    "p_kw",
    "soc_pct",
    "limit_kw",
    "rte_pct",
    "rate_cents"
  ],
  "mfg-bim-lod-parameter-audit": [
    "lod"
  ],
  "mfg-bioretention-permeable-draw": [
    "area_sf",
    "ponding_in",
    "soil_depth_in",
    "soil_void_pct",
    "soil_ksat_x100",
    "stone_depth_in",
    "stone_void_pct",
    "wqv_in"
  ],
  "mfg-boma-office-ru-load-calc": [
    "method"
  ],
  "mfg-cobie-fm-handover-fk-qa": [
    "fac",
    "floors",
    "spaces",
    "types",
    "comps",
    "systems",
    "dates"
  ],
  "mfg-composite-deck-beam-studs": [
    "L",
    "s",
    "ts",
    "fc",
    "fy",
    "d",
    "asc",
    "fu",
    "n",
    "Mu"
  ],
  "mfg-compressor-multistage-tdis": [
    "ps",
    "pd",
    "kx",
    "N",
    "eff",
    "q",
    "tin"
  ],
  "mfg-control-valve-cv-cavitation": [
    "p1",
    "p2",
    "pv",
    "pc",
    "sg",
    "fl",
    "cvr",
    "q"
  ],
  "mfg-cooling-tower-makeup-evap": [
    "heat",
    "rng",
    "coc",
    "drift",
    "wb",
    "hrs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-2d-truss-joints-equilibrium": [
    "height_ft",
    "load_kips",
    "panels",
    "span_ft"
  ],
  "mfg-3phase-pu-pf-kvar-cap-bank": [
    "base_kva",
    "kv",
    "load_kw",
    "pf_pct",
    "z_ohm_mohm"
  ],
  "mfg-aashto-flexible-pavement-sn": [
    "base_in",
    "delta_psi_x10",
    "hma_in",
    "mr_psi",
    "w18",
    "z_r_bp"
  ],
  "mfg-aci318-column-pm-interact": [
    "b_in",
    "bar_area_x100",
    "bars",
    "fc_psi",
    "fy_psi",
    "h_in",
    "is_spiral",
    "mu_kipft",
    "pu_kips",
    "tie_spacing_x10"
  ],
  "mfg-aci318-punching-shear-slab": [
    "c1_in",
    "c2_in",
    "col_pos",
    "d_in",
    "fc_psi",
    "vu_kips"
  ],
  "mfg-ashrae621-multizone-vrp": [
    "az",
    "ez",
    "pz",
    "ra",
    "rp",
    "vps",
    "vpz"
  ],
  "mfg-ashrae901-appg-pci-tieout": [
    "br",
    "bu",
    "pr",
    "pu",
    "tp"
  ],
  "mfg-asme-b313-pipe-wall-loop": [
    "ca",
    "d",
    "de",
    "em",
    "eq",
    "p",
    "s",
    "sa",
    "tw",
    "w",
    "y"
  ],
  "mfg-asme-pcc1-flange-bolt-torque": [
    "b",
    "cls",
    "db",
    "g",
    "k",
    "m",
    "n",
    "p",
    "sy",
    "tp",
    "y"
  ],
  "mfg-asme-viii-vessel-shell-head": [
    "ca",
    "d",
    "e",
    "mawp",
    "p",
    "s"
  ],
  "mfg-belt-chain-drive-center-sf": [
    "D_mm",
    "c_mm",
    "d_mm",
    "hp",
    "kind",
    "rpm",
    "service"
  ],
  "mfg-bess-peak-shaving-dispatch": [
    "intervals",
    "intervals_csv",
    "kwh",
    "limit_kw",
    "p_kw",
    "rate_cents",
    "rte_pct",
    "soc_pct"
  ],
  "mfg-bim-lod-parameter-audit": [
    "elements",
    "elements_csv",
    "lod"
  ],
  "mfg-bioretention-permeable-draw": [
    "area_sf",
    "ponding_in",
    "soil_depth_in",
    "soil_ksat_x100",
    "soil_void_pct",
    "stone_depth_in",
    "stone_void_pct",
    "wqv_in"
  ],
  "mfg-boma-office-ru-load-calc": [
    "method",
    "polys",
    "polys_csv"
  ],
  "mfg-cobie-fm-handover-fk-qa": [
    "comps",
    "dates",
    "fac",
    "floors",
    "spaces",
    "systems",
    "types"
  ],
  "mfg-composite-deck-beam-studs": [
    "L",
    "Mu",
    "asc",
    "d",
    "fc",
    "fu",
    "fy",
    "n",
    "s",
    "ts"
  ],
  "mfg-compressor-multistage-tdis": [
    "N",
    "eff",
    "kx",
    "pd",
    "ps",
    "q",
    "tin"
  ],
  "mfg-control-valve-cv-cavitation": [
    "cvr",
    "fl",
    "p1",
    "p2",
    "pc",
    "pv",
    "q",
    "sg"
  ],
  "mfg-cooling-tower-makeup-evap": [
    "coc",
    "drift",
    "heat",
    "hrs",
    "rng",
    "wb"
  ]
}.items()}
CSV_MODES = {
  "mfg-bess-peak-shaving-dispatch": [
    "intervals",
    "intervals_csv"
  ],
  "mfg-bim-lod-parameter-audit": [
    "elements",
    "elements_csv"
  ],
  "mfg-boma-office-ru-load-calc": [
    "polys",
    "polys_csv"
  ]
}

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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_truss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("panels", "span_ft", "height_ft", "load_kips")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        p = u.int_in(d["panels"], 1, 20)
        s = u.int_in(d["span_ft"], 1, 1000)
        h = u.int_in(d["height_ft"], 1, 500)
        l = u.int_in(d["load_kips"], 2, 100000)
        if p is None or s is None or h is None or l is None or l % 2 != 0:
            return u.inv(tid, "bad_input")
        half = u.div_he(l, 2)
        return {"task_id": tid, "status": "valid", "left_reaction_kips": half, "right_reaction_kips": half,
                "panel_width_ft": u.div_he(s, p), "chord_force_kips": u.div_he(l * s, 4 * h),
                "diag_force_kips": u.div_he(l * s, 2 * h), "sum_fx": 0,
                "sum_fy": half + half - l, "sum_m": half * s - u.div_he(s * l, 2)}

    def fn_check_pf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("base_kva", "kv", "z_ohm_mohm", "load_kw", "pf_pct")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        b = u.int_in(d["base_kva"], 10, 10000000)
        v = u.int_in(d["kv"], 1, 500)
        z = u.int_in(d["z_ohm_mohm"], 1, 1000000000)
        w = u.int_in(d["load_kw"], 1, 1000000)
        pf = u.int_in(d["pf_pct"], 1, 100)
        if b is None or v is None or z is None or w is None or pf is None:
            return u.inv(tid, "bad_input")
        from math import isqrt
        old = u.div_he(w * isqrt(10000 - pf * pf), pf)
        new = u.div_he(w * 31, 95)
        return {"task_id": tid, "status": "valid", "z_pu_bp": u.div_he(b * z, v * v * 100),
                "base_z_mohm": u.div_he(v * v * 1000000, b),
                "existing_kvar": old, "target_kvar": new,
                "cap_bank_kvar": old - new if old > new else 0}

    def fn_check_sn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("w18", "mr_psi", "z_r_bp", "delta_psi_x10", "hma_in", "base_in")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        w = u.int_in(d["w18"], 100, 1000000000)
        mr = u.int_in(d["mr_psi"], 1000, 100000)
        zr = u.int_in(d["z_r_bp"], -300, 0)
        dp = u.int_in(d["delta_psi_x10"], 10, 30)
        hma = u.int_in(d["hma_in"], 1, 20)
        base = u.int_in(d["base_in"], 1, 30)
        if w is None or mr is None or zr is None or dp is None or hma is None or base is None:
            return u.inv(tid, "bad_input")

        def log10f(x):
            place = 0
            ten = 1
            while ten * 10 <= x and place < 18:
                ten *= 10
                place += 1
            return place * 10000 + u.div_he((x - ten) * 10000, 9 * ten)

        lw = log10f(w)
        lm = log10f(mr)
        dl = log10f(dp) - log10f(27)
        lo = 0
        hi = 5000
        while lo < hi:
            mid = (lo + hi) // 2
            s1 = mid + 10
            ls = log10f(s1) - 10000
            p5 = u.div_he(s1 ** 5, 100000)
            if p5 < 1:
                p5 = 1
            den = 40 + u.div_he(109400, p5)
            rhs = zr * 45 + u.div_he(936 * ls, 100) - 2000 + u.div_he(dl * 100, den) + u.div_he(232 * lm, 100) - 80700
            if rhs >= lw:
                hi = mid
            else:
                lo = mid + 1
        prov = u.div_he(44 * hma + 14 * base, 10)
        return {"task_id": tid, "status": "valid", "sn_req_x10": lo, "sn_prov_x10": prov,
                "sn_ok": 1 if prov >= lo else 0, "log_w18_fp": lw,
                "deficit_x10": lo - prov if lo > prov else 0}

    def fn_check_col(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("b_in", "h_in", "fc_psi", "fy_psi", "bars", "bar_area_x100", "tie_spacing_x10", "is_spiral", "pu_kips", "mu_kipft")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        b = u.int_in(d["b_in"], 8, 60)
        h = u.int_in(d["h_in"], 8, 60)
        fc = u.int_in(d["fc_psi"], 2500, 12000)
        fy = u.int_in(d["fy_psi"], 40000, 100000)
        nb = u.int_in(d["bars"], 4, 40)
        ab = u.int_in(d["bar_area_x100"], 20, 400)
        tie = u.int_in(d["tie_spacing_x10"], 10, 600)
        sp = u.int_in(d["is_spiral"], 0, 1)
        pu = u.int_in(d["pu_kips"], 0, 100000)
        mu = u.int_in(d["mu_kipft"], 0, 1000000)
        if b is None or h is None or fc is None or fy is None or nb is None or ab is None or tie is None or sp is None or pu is None or mu is None:
            return u.inv(tid, "bad_input")
        rho = u.div_he(nb * ab * 100, b * h)
        rho_ok = 1 if rho >= 100 and rho <= 800 else 0
        tie_ok = 1 if tie <= 10 * min(b, h) else 0
        ast = nb * ab
        ac = b * h * 100 - ast
        pn0 = u.div_he(85 * fc * ac, 10000000) + u.div_he(fy * ast, 100000)
        pn = u.div_he((85 if sp == 1 else 80) * pn0, 100)
        phi = 75 if sp == 1 else 65
        ppn = u.div_he(phi * pn, 100)
        mn = u.div_he(4 * ast * fy * (h - 2), 12000000)
        pmn = u.div_he(phi * mn, 100)
        dem = u.div_he(pu * 100, ppn) + u.div_he(mu * 100, pmn)
        ins = 1 if dem <= 100 else 0
        return {"task_id": tid, "status": "valid", "rho_bp": rho, "rho_ok": rho_ok, "tie_ok": tie_ok,
                "phi_pn_kips": ppn, "phi_mn_kipft": pmn, "demand_pct": dem,
                "inside": ins, "section_ok": 1 if rho_ok == 1 and tie_ok == 1 and ins == 1 else 0}

    def fn_check_punch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("c1_in", "c2_in", "d_in", "fc_psi", "vu_kips", "col_pos")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        c1 = u.int_in(d["c1_in"], 4, 100)
        c2 = u.int_in(d["c2_in"], 4, 100)
        dd = u.int_in(d["d_in"], 2, 40)
        fc = u.int_in(d["fc_psi"], 2000, 12000)
        vu = u.int_in(d["vu_kips"], 0, 100000)
        pos = u.int_in(d["col_pos"], 0, 2)
        if c1 is None or c2 is None or dd is None or fc is None or vu is None or pos is None:
            return u.inv(tid, "bad_input")
        from math import isqrt
        if pos == 0:
            b0 = 2 * (c1 + dd) + 2 * (c2 + dd)
            al = 40
        elif pos == 1:
            b0 = 2 * (c1 + u.div_he(dd, 2)) + (c2 + dd)
            al = 30
        else:
            b0 = c1 + c2 + u.div_he(dd, 2) + u.div_he(dd, 2)
            al = 20
        beta = u.div_he((c1 if c1 > c2 else c2) * 100, c2 if c1 > c2 else c1)
        sf = isqrt(fc)
        va = 4 * sf
        vb = u.div_he((2 * beta + 400) * sf, beta)
        vc = u.div_he((al * dd + 2 * b0) * sf, b0)
        vp = min(va, vb, vc)
        vk = u.div_he(vp * b0 * dd, 1000)
        pv = u.div_he(75 * vk, 100)
        return {"task_id": tid, "status": "valid", "b0_in": b0, "beta_pct": beta, "alpha_s": al,
                "vc_psi": vp, "phi_vc_kips": pv, "punches_ok": 1 if pv >= vu else 0}

    CHECK_FNS = {
        "mfg-2d-truss-joints-equilibrium": fn_check_truss,
        "mfg-3phase-pu-pf-kvar-cap-bank": fn_check_pf,
        "mfg-aashto-flexible-pavement-sn": fn_check_sn,
        "mfg-aci318-column-pm-interact": fn_check_col,
        "mfg-aci318-punching-shear-slab": fn_check_punch,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_vrp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        req = ("rp", "pz", "ra", "az", "ez", "vpz", "vps")
        miss = []
        for name in req:
            if name not in d or d[name] is None:
                miss.append(name)
        if miss:
            return u.need(tid, miss)
        rp = u.int_in(d["rp"], 0, 1000000)
        pz = u.int_in(d["pz"], 0, 1000000)
        ra = u.int_in(d["ra"], 0, 1000000)
        az = u.int_in(d["az"], 0, 100000000)
        ez = u.int_in(d["ez"], 1, 100)
        vpz = u.int_in(d["vpz"], 1, 1000000000)
        vps = u.int_in(d["vps"], 1, 1000000000)
        for it in (rp, pz, ra, az, ez, vpz, vps):
            if it is None:
                return u.inv(tid, "E_RANGE")
        if vpz > vps:
            return u.inv(tid, "E_RANGE")
        vbz = ra * az + rp * pz
        if vbz <= 0:
            return u.inv(tid, "E_RANGE")
        zpz_bp = u.div_he(vbz * 1000000, ez * vpz)
        zpz_bp = 10000 if zpz_bp > 10000 else zpz_bp
        xs_bp = u.div_he(10000 * vpz, vps)
        raw = 10000 + xs_bp - zpz_bp
        if raw <= 0:
            return u.inv(tid, "E_RANGE")
        ev_bp = 10000 if raw >= 10000 else raw
        vou = u.div_he(10000 * vbz, ev_bp)
        return {"task_id": tid, "status": "valid", "vbz": vbz, "zpz_bp": zpz_bp, "xs_bp": xs_bp, "ev_bp": ev_bp, "vou": vou}

    def fn_check_pci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        req = ("br", "bu", "pr", "pu", "tp")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        br = u.int_in(d["br"], 1, 1000000000000)
        bu = u.int_in(d["bu"], 0, 1000000000000)
        pr = u.int_in(d["pr"], 0, 1000000000000)
        pu = u.int_in(d["pu"], 0, 1000000000000)
        tp = u.int_in(d["tp"], 0, 20000)
        for v in (br, bu, pr, pu, tp):
            if v is None:
                return u.inv(tid, "E_RANGE")
        baseline_total = bu + br
        proposed_total = pu + pr
        pci_bp = u.div_he((proposed_total - bu) * 10000, br)
        return {"task_id": tid, "status": "valid", "bbp": baseline_total, "pbp": proposed_total, "pci_bp": pci_bp, "target_bp": tp, "compliant": pci_bp <= tp}

    def fn_check_pipe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        req = ("p", "d", "s", "eq", "w", "y", "ca", "tw", "em", "de", "sa")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        p = u.int_in(d["p"], 1, 100000)
        dia = u.int_in(d["d"], 1, 10000000)
        s = u.int_in(d["s"], 1, 1000000)
        eq = u.int_in(d["eq"], 1, 100)
        w = u.int_in(d["w"], 1, 100)
        y = u.int_in(d["y"], 0, 100)
        ca = u.int_in(d["ca"], 0, 100000)
        tw = u.int_in(d["tw"], 1, 10000000)
        em = u.int_in(d["em"], 1, 100000000)
        de = u.int_in(d["de"], 0, 1000000)
        sa = u.int_in(d["sa"], 1, 1000000)
        for v in (p, dia, s, eq, w, y, ca, tw, em, de, sa):
            if v is None:
                return u.inv(tid, "E_RANGE")
        denom = 2 * (s * eq * w + 100 * p * y)
        if denom <= 0:
            return u.inv(tid, "E_RANGE")
        t_required = u.div_he(10000 * p * dia, denom) + ca
        t_mill_eff = u.div_he(875 * tw, 1000)
        import math
        leg = math.isqrt(u.div_he(3 * em * dia * de, 1000000 * sa))
        return {"task_id": tid, "status": "valid", "t_required": t_required, "t_mill_eff": t_mill_eff, "wall_ok": t_required <= t_mill_eff, "loop_leg_in": leg}

    def fn_check_flange(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        req = ("cls", "p", "g", "b", "m", "y", "n", "db", "sy", "k", "tp")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cls = u.int_in(d["cls"], 150, 2500)
        p = u.int_in(d["p"], 1, 100000)
        g = u.int_in(d["g"], 1, 1000000)
        b = u.int_in(d["b"], 1, 1000000)
        m = u.int_in(d["m"], 1, 10)
        y = u.int_in(d["y"], 1, 100000)
        n = u.int_in(d["n"], 1, 1000)
        db = u.int_in(d["db"], 1, 10000)
        sy = u.int_in(d["sy"], 1, 1000000)
        k = u.int_in(d["k"], 1, 100)
        tp = u.int_in(d["tp"], 1, 100)
        for v in (cls, p, g, b, m, y, n, db, sy, k, tp):
            if v is None:
                return u.inv(tid, "E_RANGE")
        if cls not in (150, 300, 600, 900, 1500, 2500):
            return u.inv(tid, "E_RANGE")
        pi = 3141593
        scale = 1000000
        wm1 = u.div_he(p * pi * (g * g + 8 * b * g * m), 4 * scale * scale)
        wm2 = u.div_he(pi * b * g * y, scale * scale)
        w_req = max(wm1, wm2)
        stress_psi = u.div_he(w_req * 4 * scale * scale, n * pi * db * db)
        stress_pct = u.div_he(100 * stress_psi, sy)
        torque_ftlb = u.div_he(k * sy * tp * pi * db * db * db, 480000000000000000000)
        return {"task_id": tid, "status": "valid", "wm1": wm1, "wm2": wm2, "w_req": w_req, "stress_psi": stress_psi, "stress_pct": stress_pct, "within_window": 40 <= stress_pct <= 70, "torque_ftlb": torque_ftlb}

    def fn_check_vessel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        req = ("d", "p", "s", "e", "ca", "mawp")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        diam = u.int_in(d["d"], 1, 10000000)
        p = u.int_in(d["p"], 1, 100000)
        s = u.int_in(d["s"], 1, 1000000)
        e = u.int_in(d["e"], 1, 100)
        ca = u.int_in(d["ca"], 0, 100000)
        mawp = u.int_in(d["mawp"], 1, 100000)
        for v in (diam, p, s, e, ca, mawp):
            if v is None:
                return u.inv(tid, "E_RANGE")
        den_shell = 2 * (s * e - 60 * p)
        den_ellip = 2 * s * e - 20 * p
        den_hemi = 4 * s * e - 40 * p
        if den_shell <= 0 or den_ellip <= 0 or den_hemi <= 0:
            return u.inv(tid, "E_RANGE")
        t_shell = u.div_he(100 * p * diam, den_shell) + ca
        t_elliptical = u.div_he(100 * p * diam, den_ellip) + ca
        t_hemispherical = u.div_he(100 * p * diam, den_hemi) + ca
        hydro_test_psi = u.div_he(13 * mawp, 10)
        return {"task_id": tid, "status": "valid", "t_shell": t_shell, "t_elliptical": t_elliptical, "t_hemispherical": t_hemispherical, "hydro_test_psi": hydro_test_psi}

    CHECK_FNS = {
        "mfg-ashrae621-multizone-vrp": fn_check_vrp,
        "mfg-ashrae901-appg-pci-tieout": fn_check_pci,
        "mfg-asme-b313-pipe-wall-loop": fn_check_pipe,
        "mfg-asme-pcc1-flange-bolt-torque": fn_check_flange,
        "mfg-asme-viii-vessel-shell-head": fn_check_vessel,
    }
    return CHECK_FNS


def _init_b2():
    import json

    def check_belt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("kind", "d_mm", "D_mm", "c_mm", "rpm", "hp", "service")
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        kind, svc = d["kind"], d["service"]
        if not isinstance(kind, str) or kind not in ("v_belt", "chain"):
            return u.inv(tid, "BAD_KIND")
        if not isinstance(svc, str) or svc not in ("smooth", "normal", "heavy", "shock"):
            return u.inv(tid, "BAD_SERVICE")
        d1 = u.int_in(d["d_mm"], 10, 100000)
        d2 = u.int_in(d["D_mm"], 10, 100000)
        c = u.int_in(d["c_mm"], 50, 1000000)
        rpm = u.int_in(d["rpm"], 1, 1000000)
        hp = u.int_in(d["hp"], 1, 1000000)
        if d1 is None or d2 is None or c is None or rpm is None or hp is None:
            return u.inv(tid, "BAD_NUM")
        if d2 <= d1:
            return u.inv(tid, "BAD_DIAMETER")
        fac = 60 if kind == "v_belt" else 57
        wrap = 18000 - u.div_he(fac * 100 * (d2 - d1), c)
        if wrap < 12000:
            return u.inv(tid, "WRAP_LOW")
        sf = {"smooth": 100, "normal": 125, "heavy": 150, "shock": 175}[svc]
        ratio = u.div_he(d2 * 100, d1)
        pitch = 2 * c + u.div_he(355 * (d2 + d1), 226) + u.div_he((d2 - d1) * (d2 - d1), 4 * c)
        if kind == "v_belt":
            strand = 1
        elif hp <= 15:
            strand = 1
        elif hp <= 40:
            strand = 2
        elif hp <= 120:
            strand = 3
        else:
            strand = 4
        return {"task_id": tid, "status": "valid", "pitch_length_mm": pitch,
                "wrap_deg_x100": wrap, "ratio_x100": ratio, "strand_count": strand,
                "service_factor_x100": sf, "design_hp_x100": hp * sf}

    def check_bess(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("kwh", "p_kw", "soc_pct", "limit_kw", "rte_pct", "rate_cents")
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        has_j = "intervals" in d and d["intervals"] is not None
        has_c = "intervals_csv" in d and d["intervals_csv"] is not None
        if not has_j and not has_c:
            return u.need(tid, ["intervals"])
        kwh = u.int_in(d["kwh"], 1, 100000)
        p = u.int_in(d["p_kw"], 1, 100000)
        soc0 = u.int_in(d["soc_pct"], 10, 90)
        lim = u.int_in(d["limit_kw"], 1, 1000000)
        rte = u.int_in(d["rte_pct"], 50, 100)
        rate = u.int_in(d["rate_cents"], 1, 1000000)
        if kwh is None or p is None or soc0 is None or lim is None or rte is None or rate is None:
            return u.inv(tid, "BAD_NUM")
        vals = []
        if has_j:
            raw = d["intervals"]
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "BAD_INTERVALS")
            for x in raw:
                v = u.int_in(x, 0, 1000000)
                if v is None:
                    return u.inv(tid, "BAD_INTERVALS")
                vals.append(v)
        else:
            raw = d["intervals_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            rows = u.parse_csv(raw, ("kw",), max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "BAD_CSV")
            if len(rows[0]) == 1 and rows[0][0] == "kw":
                rows = rows[1:]
            if len(rows) == 0:
                return u.inv(tid, "BAD_CSV")
            for row in rows:
                if not isinstance(row, list) or len(row) != 1:
                    return u.inv(tid, "BAD_CSV")
                v = u.csv_int(row[0], 0, 1000000)
                if v is None:
                    return u.inv(tid, "BAD_CSV")
                vals.append(v)
        cap = kwh * 4
        lo = u.div_he(cap * 10, 100)
        hi = u.div_he(cap * 90, 100)
        soc = u.div_he(cap * soc0, 100)
        if soc < lo:
            soc = lo
        if soc > hi:
            soc = hi
        peak0 = max(vals)
        peak = 0
        for load in vals:
            grid = load
            if load > lim:
                need = load - lim
                avail = soc - lo
                dis = min(need, p, avail)
                if dis < 0:
                    dis = 0
                soc -= dis
                grid = load - dis
            elif load < lim:
                head = lim - load
                room = hi - soc
                if room > 0 and head > 0:
                    c = min(p, head, u.div_he(room * 100, rte))
                    while c > 0 and u.div_he(c * rte, 100) > room:
                        c -= 1
                    if c > 0:
                        soc += u.div_he(c * rte, 100)
                        grid = load + c
            if grid > peak:
                peak = grid
        return {"task_id": tid, "status": "valid", "interval_count": len(vals),
                "peak_before_kw": peak0, "peak_after_kw": peak,
                "demand_charge_cents": peak * rate,
                "savings_cents": (peak0 - peak) * rate, "end_soc_qk": soc}

    def check_bim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "lod" not in d or d["lod"] is None or d["lod"] == "":
            return u.need(tid, ["lod"])
        lod = u.int_in(d["lod"], 100, 500)
        if lod is None or lod not in (100, 200, 300, 350, 400, 500):
            return u.inv(tid, "BAD_LOD")
        has_j = "elements" in d and d["elements"] is not None
        has_c = "elements_csv" in d and d["elements_csv"] is not None
        if not has_j and not has_c:
            return u.need(tid, ["elements"])
        cats = ("wall", "door", "beam", "hvac_equipment")
        rows = []
        if has_j:
            raw = d["elements"]
            if not isinstance(raw, list) or len(raw) > 50 or len(raw) == 0:
                return u.inv(tid, "BAD_ELEMENTS")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "BAD_ELEMENTS")
                cat = r.get("category")
                if not isinstance(cat, str) or cat not in cats:
                    return u.inv(tid, "BAD_CATEGORY")
                om = r.get("omniclass")
                un = r.get("uniclass")
                if not isinstance(om, str) or not isinstance(un, str):
                    return u.inv(tid, "BAD_ELEMENTS")
                fr = u.int_in(r.get("fire_rating"), 0, 10000)
                ld = u.int_in(r.get("load_psf"), 0, 1000000)
                tg = r.get("has_tag")
                if fr is None or ld is None or not isinstance(tg, bool):
                    return u.inv(tid, "BAD_ELEMENTS")
                rows.append((cat, om, un, fr, ld, tg))
        else:
            raw = d["elements_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            hdr = ("category", "omniclass", "uniclass", "fire_rating", "load_psf", "has_tag")
            pr = u.parse_csv(raw, hdr, max_rows=50)
            if pr is None or len(pr) == 0:
                return u.inv(tid, "BAD_CSV")
            if isinstance(pr[0], list) and len(pr[0]) == 6 and pr[0][0] == "category":
                pr = pr[1:]
            if len(pr) == 0:
                return u.inv(tid, "BAD_CSV")
            for r in pr:
                if not isinstance(r, list) or len(r) != 6:
                    return u.inv(tid, "BAD_CSV")
                cat = r[0]
                if cat not in cats:
                    return u.inv(tid, "BAD_CATEGORY")
                fr = u.csv_int(r[3], 0, 10000)
                ld = u.csv_int(r[4], 0, 1000000)
                tg = u.csv_bool(r[5])
                if fr is None or ld is None or tg is None:
                    return u.inv(tid, "BAD_CSV")
                rows.append((cat, r[1], r[2], fr, ld, tg))
        mo = mu = mf = ml = mt = failed = 0
        for cat, om, un, fr, ld, tg in rows:
            bad = False
            if lod >= 200:
                if not om.strip():
                    mo += 1
                    bad = True
                if not un.strip():
                    mu += 1
                    bad = True
            if cat == "wall":
                if lod >= 300 and fr <= 0:
                    mf += 1
                    bad = True
                if lod >= 400 and ld <= 0:
                    ml += 1
                    bad = True
                if lod >= 500 and not tg:
                    mt += 1
                    bad = True
            elif cat == "door":
                if lod >= 300 and fr <= 0:
                    mf += 1
                    bad = True
                if lod >= 400 and not tg:
                    mt += 1
                    bad = True
            elif cat == "beam":
                if lod >= 350 and ld <= 0:
                    ml += 1
                    bad = True
                if lod >= 500 and not tg:
                    mt += 1
                    bad = True
            else:
                if lod >= 300 and ld <= 0:
                    ml += 1
                    bad = True
                if lod >= 400 and not tg:
                    mt += 1
                    bad = True
            if bad:
                failed += 1
        return {"task_id": tid, "status": "valid", "checked": len(rows),
                "failed": failed, "compliant": failed == 0,
                "missing_omniclass": mo, "missing_uniclass": mu,
                "missing_fire": mf, "missing_load": ml, "missing_tag": mt}

    def check_bio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("area_sf", "ponding_in", "soil_depth_in", "soil_void_pct",
               "soil_ksat_x100", "stone_depth_in", "stone_void_pct", "wqv_in")
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        area = u.int_in(d["area_sf"], 1, 100000000)
        pond = u.int_in(d["ponding_in"], 0, 240)
        sd = u.int_in(d["soil_depth_in"], 0, 240)
        sv = u.int_in(d["soil_void_pct"], 0, 50)
        ks = u.int_in(d["soil_ksat_x100"], 1, 10000)
        st = u.int_in(d["stone_depth_in"], 0, 240)
        tv = u.int_in(d["stone_void_pct"], 0, 60)
        wq = u.int_in(d["wqv_in"], 1, 24)
        if area is None or pond is None or sd is None or sv is None or ks is None or st is None or tv is None or wq is None:
            return u.inv(tid, "BAD_NUM")
        wqv_cf = u.div_he(area * wq, 12)
        storage = u.div_he(area * (pond * 100 + sd * sv + st * tv), 1200)
        draw = u.div_he(wq * 10000, ks)
        ok_store = storage >= wqv_cf
        ok_draw = draw <= 4800
        return {"task_id": tid, "status": "valid", "wqv_cf": wqv_cf,
                "storage_cf": storage, "margin_cf": storage - wqv_cf,
                "drawdown_hours_x100": draw, "adequate": ok_store,
                "drawdown_ok": ok_draw, "compliant": ok_store and ok_draw}

    def check_boma(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_INPUT")
        method = d.get("method")
        if method is None or method == "":
            return u.need(tid, ["method"])
        if not isinstance(method, str) or method not in {"A", "B"}:
            return u.inv(tid, "BAD_METHOD")
        raw_json = d.get("polys")
        raw_csv = d.get("polys_csv")
        if raw_json is None and raw_csv is None:
            return u.need(tid, ["polys"])
        allowed_roles = frozenset(("suite", "floor_common", "service", "vertical"))
        suite_areas = []
        bucket = {"suite": 0, "floor_common": 0, "service": 0, "vertical": 0}
        if raw_json is not None:
            if not isinstance(raw_json, list) or not (1 <= len(raw_json) <= 50):
                return u.inv(tid, "BAD_POLYS")
            for item in raw_json:
                if not isinstance(item, list) or len(item) != 3:
                    return u.inv(tid, "BAD_POLYS")
                label, kind, sqft_raw = item
                if not isinstance(label, str) or not label:
                    return u.inv(tid, "BAD_POLYS")
                if not isinstance(kind, str) or kind not in allowed_roles:
                    return u.inv(tid, "BAD_ROLE")
                sqft = u.int_in(sqft_raw, 1, 100000000)
                if sqft is None:
                    return u.inv(tid, "BAD_POLYS")
                bucket[kind] += sqft
                if kind == "suite":
                    suite_areas.append(sqft)
        else:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "BAD_CSV")
            parsed = u.parse_csv(raw_csv, ("poly", "role", "area_sf"), max_rows=50)
            if not parsed:
                return u.inv(tid, "BAD_CSV")
            start_idx = 1 if (isinstance(parsed[0], list) and len(parsed[0]) == 3 and parsed[0][0] == "poly") else 0
            data_rows = parsed[start_idx:]
            if not data_rows:
                return u.inv(tid, "BAD_CSV")
            for rec in data_rows:
                if not isinstance(rec, list) or len(rec) != 3 or not isinstance(rec[0], str) or not rec[0]:
                    return u.inv(tid, "BAD_CSV")
                if rec[1] not in allowed_roles:
                    return u.inv(tid, "BAD_ROLE")
                sqft = u.csv_int(rec[2], 1, 100000000)
                if sqft is None:
                    return u.inv(tid, "BAD_CSV")
                bucket[rec[1]] += sqft
                if rec[1] == "suite":
                    suite_areas.append(sqft)
        usable_sf = bucket["suite"]
        if usable_sf <= 0:
            return u.inv(tid, "NO_SUITE")
        common_sf = bucket["floor_common"]
        service_sf = bucket["service"]
        vertical_sf = bucket["vertical"]
        gross_sf = usable_sf + common_sf + service_sf + vertical_sf
        n_suites = len(suite_areas)

        def _share(weights, total_w, pool):
            alloc = [(w * pool) // total_w for w in weights]
            extra = pool - sum(alloc)
            for idx in range(extra):
                alloc[idx % len(alloc)] += 1
            return alloc

        if method == "A":
            load_x10000 = u.div_he(gross_sf * 10000, usable_sf)
            rentable_sf = sum(_share(suite_areas, usable_sf, gross_sf))
        else:
            floor_sf = usable_sf + common_sf
            load_x10000 = u.div_he(floor_sf * 10000, usable_sf)
            common_alloc = _share(suite_areas, usable_sf, common_sf)
            floor_bases = [suite_areas[j] + common_alloc[j] for j in range(n_suites)]
            core_alloc = _share(floor_bases, floor_sf, service_sf + vertical_sf)
            rentable_sf = sum(floor_bases[j] + core_alloc[j] for j in range(n_suites))
        return {
            "task_id": tid,
            "status": "valid",
            "suite_count": n_suites,
            "usable_total": usable_sf,
            "common_total": common_sf,
            "service_total": service_sf,
            "vertical_total": vertical_sf,
            "gross_total": gross_sf,
            "load_factor_x10000": load_x10000,
            "rentable_total": rentable_sf,
            "tieout": rentable_sf == gross_sf,
        }

    CHECK_FNS = {
        "mfg-belt-chain-drive-center-sf": check_belt,
        "mfg-bess-peak-shaving-dispatch": check_bess,
        "mfg-bim-lod-parameter-audit": check_bim,
        "mfg-bioretention-permeable-draw": check_bio,
        "mfg-boma-office-ru-load-calc": check_boma,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_cobie(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = ["fac", "floors", "spaces", "types", "comps", "systems", "dates"]
        miss = []
        for f in required:
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        fac = u.str_id(d.get("fac"))
        if fac is None:
            return u.inv(tid, "bad_input")
        parent = {}
        for key, field in (("fl", "floors"), ("ty", "types")):
            arr = d.get(field)
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            seen = set()
            for item in arr:
                val = u.str_id(item)
                if val is None or val in seen:
                    return u.inv(tid, "bad_input")
                seen.add(val)
            parent[key] = seen
        chain = (("spaces", parent["fl"]), ("comps", parent["ty"]))
        ids = {}
        for field, valid_parents in chain:
            arr = d.get(field)
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            seen = set()
            for item in arr:
                if not isinstance(item, str) or item.count(":") != 1:
                    return u.inv(tid, "bad_input")
                parts = item.split(":")
                left = u.str_id(parts[0])
                right = u.str_id(parts[1])
                if left is None or right is None or left in seen:
                    return u.inv(tid, "bad_input")
                if right not in valid_parents:
                    return u.inv(tid, "bad_input")
                seen.add(left)
            ids[field] = seen
        arr = d.get("systems")
        if not isinstance(arr, list):
            return u.inv(tid, "bad_input")
        seen = set()
        for item in arr:
            if not isinstance(item, str) or item.count(":") != 1:
                return u.inv(tid, "bad_input")
            parts = item.split(":")
            left = u.str_id(parts[0])
            right = u.str_id(parts[1])
            if left is None or right is None or left in seen:
                return u.inv(tid, "bad_input")
            if right not in ids["comps"]:
                return u.inv(tid, "bad_input")
            seen.add(left)
        ids["systems"] = seen
        dates = d.get("dates")
        if not isinstance(dates, list):
            return u.inv(tid, "bad_input")
        cnt = 0
        hi = 0
        for item in dates:
            parsed = u.parse_date(item)
            if parsed is None:
                return u.inv(tid, "bad_input")
            cnt += 1
            ordv = parsed.toordinal()
            if ordv > hi:
                hi = ordv
        return {
            "task_id": tid, "status": "valid", "facility_len": len(fac),
            "floors": len(parent["fl"]), "spaces": len(ids["spaces"]),
            "types": len(parent["ty"]), "comps": len(ids["comps"]),
            "systems": len(ids["systems"]), "dates": cnt, "max_date_ord": hi,
        }

    def fn_check_composite(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("L", "s", "ts", "fc", "fy", "d", "asc", "fu", "n", "Mu")
        miss = [k for k in need if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vals = [
            u.int_in(d[k], lo, hi)
            for k, lo, hi in (
                ("L", 1, 100000), ("s", 1, 100000), ("ts", 1, 100),
                ("fc", 500, 20000), ("fy", 20, 150), ("d", 1, 1000),
                ("asc", 1, 100000), ("fu", 20, 150), ("n", 1, 100000),
                ("Mu", 0, 10000000),
            )
        ]
        if any(v is None for v in vals):
            return u.inv(tid, "bad_input")
        L, s, ts, fc, fy, dd, asc, fu, n, mu = vals
        b_eff = min(u.div_he(L, 4), s)
        ecv = 57000 * math.isqrt(fc)
        sroot = math.isqrt(fc * ecv)
        nom = u.div_he(asc * sroot, 2000)
        cap = u.div_he(3 * asc * fu, 4)
        qn = nom if nom < cap else cap
        total = n * qn
        pressure = u.div_he(85 * fc * b_eff, 100)
        if pressure <= 0:
            return u.inv(tid, "bad_input")
        am = u.div_he(total * 1000, pressure)
        arm = u.div_he(dd * 1000, 2) + ts * 1000 - u.div_he(am, 2)
        mn = u.div_he(total * arm, 1000)
        phimn = u.div_he(u.div_he(9 * mn, 10), 12000)
        return {
            "task_id": tid, "status": "valid", "b_eff_in": b_eff, "qn_lb": qn,
            "a_milli": am, "phi_mn_kip_ft": phimn, "ok": phimn >= mu,
        }

    def fn_check_compressor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("ps", "pd", "kx", "N", "eff", "q", "tin")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ps = u.int_in(d["ps"], 1, 10000)
        pd = u.int_in(d["pd"], 1, 10000)
        kx = u.int_in(d["kx"], 110, 170)
        N = u.int_in(d["N"], 1, 10)
        eff = u.int_in(d["eff"], 30, 100)
        q = u.int_in(d["q"], 1, 1000000)
        tin = u.int_in(d["tin"], -100, 2000)
        if ps is None or pd is None or kx is None or N is None or eff is None or q is None or tin is None:
            return u.inv(tid, "bad_input")
        if pd <= ps:
            return u.inv(tid, "bad_input")

        def root_floor(value, degree):
            if value < 2:
                return value
            low = 1
            high = 1
            while high ** degree <= value:
                high = high * 2
            while low + 1 < high:
                middle = (low + high) // 2
                if middle ** degree <= value:
                    low = middle
                else:
                    high = middle
            return low

        scaled = u.div_he(pd * (1000 ** N), ps)
        rp = root_floor(scaled, N)
        y = root_floor((rp ** (kx - 100)) * (1000 ** 100), kx)
        tin_r = tin + 460
        dr = u.div_he(tin_r * (y - 1000), 10 * eff)
        tout = tin_r + dr - 460
        each = u.div_he(q * dr * 1080, 1000)
        total_cool = each * (N - 1)
        kw = u.div_he(q * (pd - ps) * 144 * 7457, 3300000 * eff)
        return {
            "task_id": tid, "status": "valid", "rp_milli": rp, "y_milli": y,
            "tout_f": tout, "cooler_btu_hr": total_cool, "shaft_kw": kw,
        }

    def fn_check_valve(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("p1", "p2", "pv", "pc", "sg", "fl", "cvr", "q")
        miss = [k for k in fields if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        got = []
        for k, lo, hi in (
            ("p1", 1, 100000), ("p2", 1, 100000), ("pv", 0, 100000),
            ("pc", 1, 100000), ("sg", 100, 3000), ("fl", 50, 100),
            ("cvr", 1, 100000), ("q", 1, 1000000),
        ):
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            got.append(v)
        p1, p2, pv, pc, sg, fl, cvr, q = got
        if p2 >= p1 or pv >= pc or pv >= p1:
            return u.inv(tid, "bad_input")
        ffsq = math.isqrt(u.div_he(pv * 1000000, pc))
        ff = 960 - u.div_he(280 * ffsq, 1000)
        term = p1 * 1000 - u.div_he(ff * pv, 1000)
        dpmax = u.div_he(fl * fl * term, 10000)
        if dpmax <= 0:
            return u.inv(tid, "bad_input")
        dpact = (p1 - p2) * 1000
        choked = dpact > dpmax
        use_dp = dpact if dpact < dpmax else dpmax
        if use_dp <= 0:
            return u.inv(tid, "bad_input")
        isqrt_term = math.isqrt(u.div_he(sg * 1000000, use_dp))
        cv = u.div_he(q * isqrt_term, 10)
        sigma = u.div_he((p1 - pv) * 100, p1 - p2)
        stroke = u.div_he(cv, cvr)
        return {
            "task_id": tid, "status": "valid", "dp_choked_milli": dpmax,
            "cv_x100": cv, "choked": choked, "sigma_x100": sigma,
            "stroke_pct": stroke, "ok": stroke <= 90,
        }

    def fn_check_tower(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("heat", "rng", "coc", "drift", "wb", "hrs")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        heat = u.int_in(d["heat"], 1000, 1000000000000)
        rng = u.int_in(d["rng"], 1, 100)
        coc = u.int_in(d["coc"], 101, 1000)
        drift = u.int_in(d["drift"], 0, 1000)
        wb = u.int_in(d["wb"], -100, 150)
        hrs = u.int_in(d["hrs"], 1, 8784)
        if any(v is None for v in (heat, rng, coc, drift, wb, hrs)):
            return u.inv(tid, "bad_input")
        gpm = u.div_he(heat, 500 * rng)
        evap = u.div_he(8 * gpm * rng, 10)
        driftm = u.div_he(gpm * drift, 100)
        blow = u.div_he(evap * 100, coc - 100)
        makeup = evap + driftm + blow
        annual = u.div_he(makeup * 60 * 24 * hrs, 1000)
        return {
            "task_id": tid, "status": "valid", "gpm": gpm,
            "e_gpm_milli": evap, "d_gpm_milli": driftm,
            "b_gpm_milli": blow, "makeup_gpm_milli": makeup,
            "annual_gal": annual, "wb_f": wb,
        }

    CHECK_FNS = {
        "mfg-cobie-fm-handover-fk-qa": fn_check_cobie,
        "mfg-composite-deck-beam-studs": fn_check_composite,
        "mfg-compressor-multistage-tdis": fn_check_compressor,
        "mfg-control-valve-cv-cavitation": fn_check_valve,
        "mfg-cooling-tower-makeup-evap": fn_check_tower,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
