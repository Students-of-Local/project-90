#!/usr/bin/env python3
"""Deterministic renderer for mfg-2d-truss-joints-equilibrium."""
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
import sys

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
    def fn_render_truss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("panels", "span_ft", "height_ft", "load_kips")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        a = u.int_in(d["panels"], 1, 20)
        b = u.int_in(d["span_ft"], 1, 1000)
        c = u.int_in(d["height_ft"], 1, 500)
        e = u.int_in(d["load_kips"], 2, 100000)
        if a is None or b is None or c is None or e is None or e % 2:
            return u.inv(tid, "bad_input")
        r = u.div_he(e, 2)
        return {"task_id": tid, "status": "valid", "left_reaction_kips": r, "right_reaction_kips": r,
                "panel_width_ft": u.div_he(b, a), "chord_force_kips": u.div_he(e * b, c * 4),
                "diag_force_kips": u.div_he(e * b, c * 2), "sum_fx": 0,
                "sum_fy": r + r - e, "sum_m": r * b - u.div_he(e * b, 2)}

    def fn_render_pf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("base_kva", "kv", "z_ohm_mohm", "load_kw", "pf_pct")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        base = u.int_in(d["base_kva"], 10, 10000000)
        kv = u.int_in(d["kv"], 1, 500)
        z = u.int_in(d["z_ohm_mohm"], 1, 1000000000)
        kw = u.int_in(d["load_kw"], 1, 1000000)
        pf = u.int_in(d["pf_pct"], 1, 100)
        if base is None or kv is None or z is None or kw is None or pf is None:
            return u.inv(tid, "bad_input")
        from math import isqrt
        qe = u.div_he(kw * isqrt(10000 - pf * pf), pf)
        qt = u.div_he(kw * 31, 95)
        cap = qe - qt if qe > qt else 0
        return {"task_id": tid, "status": "valid", "z_pu_bp": u.div_he(z * base, kv * kv * 100),
                "base_z_mohm": u.div_he(kv * kv * 1000000, base),
                "existing_kvar": qe, "target_kvar": qt, "cap_bank_kvar": cap}

    def fn_render_sn(tid, d, u):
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

        def l10(x):
            dg = 0
            p = 1
            while p * 10 <= x and dg < 18:
                p *= 10
                dg += 1
            return dg * 10000 + u.div_he((x - p) * 10000, 9 * p)

        lw = l10(w)
        lm = l10(mr)
        dlog = l10(dp) - l10(27)
        lo = 0
        hi = 5000
        while lo < hi:
            mid = (lo + hi) // 2
            s1 = mid + 10
            ls = l10(s1) - 10000
            p5 = u.div_he(s1 ** 5, 100000)
            if p5 < 1:
                p5 = 1
            den = 40 + u.div_he(109400, p5)
            rhs = zr * 45 + u.div_he(936 * ls, 100) - 2000 + u.div_he(dlog * 100, den) + u.div_he(232 * lm, 100) - 80700
            if rhs >= lw:
                hi = mid
            else:
                lo = mid + 1
        snp = u.div_he(44 * hma + 14 * base, 10)
        return {"task_id": tid, "status": "valid", "sn_req_x10": lo, "sn_prov_x10": snp,
                "sn_ok": 1 if snp >= lo else 0, "log_w18_fp": lw,
                "deficit_x10": lo - snp if lo > snp else 0}

    def fn_render_col(tid, d, u):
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
        rho_ok = 1 if 100 <= rho <= 800 else 0
        tie_ok = 1 if tie <= 10 * (b if b < h else h) else 0
        ast = nb * ab
        ag = b * h * 100
        pn0 = u.div_he(85 * fc * (ag - ast), 10000000) + u.div_he(fy * ast, 100000)
        pn = u.div_he((85 if sp else 80) * pn0, 100)
        phi = 75 if sp else 65
        ppn = u.div_he(phi * pn, 100)
        deff = h - 2
        mn = u.div_he(4 * ast * fy * deff, 12000000)
        pmn = u.div_he(phi * mn, 100)
        dem = u.div_he(pu * 100, ppn) + u.div_he(mu * 100, pmn)
        ins = 1 if dem <= 100 else 0
        return {"task_id": tid, "status": "valid", "rho_bp": rho, "rho_ok": rho_ok, "tie_ok": tie_ok,
                "phi_pn_kips": ppn, "phi_mn_kipft": pmn, "demand_pct": dem,
                "inside": ins, "section_ok": 1 if rho_ok and tie_ok and ins else 0}

    def fn_render_punch(tid, d, u):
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
            b0 = (c1 + u.div_he(dd, 2)) + (c2 + u.div_he(dd, 2))
            al = 20
        beta = u.div_he(max(c1, c2) * 100, min(c1, c2))
        sf = isqrt(fc)
        va = 4 * sf
        vb = u.div_he((2 * beta + 400) * sf, beta)
        vc = u.div_he((al * dd + 2 * b0) * sf, b0)
        vp = min(va, vb, vc)
        vk = u.div_he(vp * b0 * dd, 1000)
        pv = u.div_he(75 * vk, 100)
        return {"task_id": tid, "status": "valid", "b0_in": b0, "beta_pct": beta, "alpha_s": al,
                "vc_psi": vp, "phi_vc_kips": pv, "punches_ok": 1 if pv >= vu else 0}

    RENDER_FNS = {
        "mfg-2d-truss-joints-equilibrium": fn_render_truss,
        "mfg-3phase-pu-pf-kvar-cap-bank": fn_render_pf,
        "mfg-aashto-flexible-pavement-sn": fn_render_sn,
        "mfg-aci318-column-pm-interact": fn_render_col,
        "mfg-aci318-punching-shear-slab": fn_render_punch,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_vrp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        fields = ("rp", "pz", "ra", "az", "ez", "vpz", "vps")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = (
            u.int_in(d["rp"], 0, 1000000), u.int_in(d["pz"], 0, 1000000),
            u.int_in(d["ra"], 0, 1000000), u.int_in(d["az"], 0, 100000000),
            u.int_in(d["ez"], 1, 100), u.int_in(d["vpz"], 1, 1000000000),
            u.int_in(d["vps"], 1, 1000000000),
        )
        if any(x is None for x in vals):
            return u.inv(tid, "E_RANGE")
        rp, pz, ra, az, ez, vpz, vps = vals
        if vpz > vps:
            return u.inv(tid, "E_RANGE")
        vbz = rp * pz + ra * az
        if vbz <= 0:
            return u.inv(tid, "E_RANGE")
        zpz = u.div_he(vbz * 1000000, vpz * ez)
        if zpz > 10000:
            zpz = 10000
        xs = u.div_he(vpz * 10000, vps)
        raw_ev = 10000 + xs - zpz
        if raw_ev <= 0:
            return u.inv(tid, "E_RANGE")
        ev = raw_ev if raw_ev < 10000 else 10000
        vou = u.div_he(vbz * 10000, ev)
        return {"task_id": tid, "status": "valid", "vbz": vbz, "zpz_bp": zpz, "xs_bp": xs, "ev_bp": ev, "vou": vou}

    def fn_render_pci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        fields = ("br", "bu", "pr", "pu", "tp")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = (
            u.int_in(d["br"], 1, 1000000000000), u.int_in(d["bu"], 0, 1000000000000),
            u.int_in(d["pr"], 0, 1000000000000), u.int_in(d["pu"], 0, 1000000000000),
            u.int_in(d["tp"], 0, 20000),
        )
        if any(x is None for x in vals):
            return u.inv(tid, "E_RANGE")
        br, bu, pr, pu, tp = vals
        bbp = br + bu
        pbp = pr + pu
        pci = u.div_he((pbp - bu) * 10000, br)
        return {"task_id": tid, "status": "valid", "bbp": bbp, "pbp": pbp, "pci_bp": pci, "target_bp": tp, "compliant": pci <= tp}

    def fn_render_pipe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        fields = ("p", "d", "s", "eq", "w", "y", "ca", "tw", "em", "de", "sa")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = (
            u.int_in(d["p"], 1, 100000), u.int_in(d["d"], 1, 10000000),
            u.int_in(d["s"], 1, 1000000), u.int_in(d["eq"], 1, 100),
            u.int_in(d["w"], 1, 100), u.int_in(d["y"], 0, 100),
            u.int_in(d["ca"], 0, 100000), u.int_in(d["tw"], 1, 10000000),
            u.int_in(d["em"], 1, 100000000), u.int_in(d["de"], 0, 1000000),
            u.int_in(d["sa"], 1, 1000000),
        )
        if any(x is None for x in vals):
            return u.inv(tid, "E_RANGE")
        p, diam, s, eq, w, y, ca, tw, em, de, sa = vals
        den = 2 * (s * eq * w + 100 * p * y)
        if den <= 0:
            return u.inv(tid, "E_RANGE")
        t_req = u.div_he(p * diam * 10000, den) + ca
        t_eff = u.div_he(tw * 875, 1000)
        import math
        loop_sq = u.div_he(3 * em * diam * de, sa * 1000000)
        loop_leg = math.isqrt(loop_sq)
        return {"task_id": tid, "status": "valid", "t_required": t_req, "t_mill_eff": t_eff, "wall_ok": t_req <= t_eff, "loop_leg_in": loop_leg}

    def fn_render_flange(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        fields = ("cls", "p", "g", "b", "m", "y", "n", "db", "sy", "k", "tp")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = (
            u.int_in(d["cls"], 150, 2500), u.int_in(d["p"], 1, 100000),
            u.int_in(d["g"], 1, 1000000), u.int_in(d["b"], 1, 1000000),
            u.int_in(d["m"], 1, 10), u.int_in(d["y"], 1, 100000),
            u.int_in(d["n"], 1, 1000), u.int_in(d["db"], 1, 10000),
            u.int_in(d["sy"], 1, 1000000), u.int_in(d["k"], 1, 100),
            u.int_in(d["tp"], 1, 100),
        )
        if any(x is None for x in vals):
            return u.inv(tid, "E_RANGE")
        cls, p, g, b, m, y, n, db, sy, k, tp = vals
        if cls not in (150, 300, 600, 900, 1500, 2500):
            return u.inv(tid, "E_RANGE")
        pi = 3141593
        scale = 1000000
        wm1 = u.div_he(p * pi * (g * g + 8 * b * g * m), 4 * scale * scale)
        wm2 = u.div_he(pi * b * g * y, scale * scale)
        w_req = wm1 if wm1 >= wm2 else wm2
        stress = u.div_he(w_req * 4 * scale * scale, n * pi * db * db)
        stress_pct = u.div_he(stress * 100, sy)
        torque = u.div_he(k * sy * tp * pi * db * db * db, 100 * 1000 * 100 * 4 * scale * scale * 12)
        return {"task_id": tid, "status": "valid", "wm1": wm1, "wm2": wm2, "w_req": w_req, "stress_psi": stress, "stress_pct": stress_pct, "within_window": 40 <= stress_pct <= 70, "torque_ftlb": torque}

    def fn_render_vessel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        fields = ("d", "p", "s", "e", "ca", "mawp")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = (
            u.int_in(d["d"], 1, 10000000), u.int_in(d["p"], 1, 100000),
            u.int_in(d["s"], 1, 1000000), u.int_in(d["e"], 1, 100),
            u.int_in(d["ca"], 0, 100000), u.int_in(d["mawp"], 1, 100000),
        )
        if any(x is None for x in vals):
            return u.inv(tid, "E_RANGE")
        diam, p, s, e, ca, mawp = vals
        d1 = 2 * (s * e - 60 * p)
        d2 = 2 * s * e - 20 * p
        d3 = 4 * s * e - 40 * p
        if d1 <= 0 or d2 <= 0 or d3 <= 0:
            return u.inv(tid, "E_RANGE")
        t_shell = u.div_he(p * diam * 100, d1) + ca
        t_ellip = u.div_he(p * diam * 100, d2) + ca
        t_hemi = u.div_he(p * diam * 100, d3) + ca
        hydro = u.div_he(13 * mawp, 10)
        return {"task_id": tid, "status": "valid", "t_shell": t_shell, "t_elliptical": t_ellip, "t_hemispherical": t_hemi, "hydro_test_psi": hydro}

    RENDER_FNS = {
        "mfg-ashrae621-multizone-vrp": fn_render_vrp,
        "mfg-ashrae901-appg-pci-tieout": fn_render_pci,
        "mfg-asme-b313-pipe-wall-loop": fn_render_pipe,
        "mfg-asme-pcc1-flange-bolt-torque": fn_render_flange,
        "mfg-asme-viii-vessel-shell-head": fn_render_vessel,
    }
    return RENDER_FNS


def _init_b2():
    import json

    def render_belt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("kind", "d_mm", "D_mm", "c_mm", "rpm", "hp", "service")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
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
            strands = 1
        elif hp <= 15:
            strands = 1
        elif hp <= 40:
            strands = 2
        elif hp <= 120:
            strands = 3
        else:
            strands = 4
        return {"task_id": tid, "status": "valid", "pitch_length_mm": pitch,
                "wrap_deg_x100": wrap, "ratio_x100": ratio, "strand_count": strands,
                "service_factor_x100": sf, "design_hp_x100": hp * sf}

    def render_bess(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("kwh", "p_kw", "soc_pct", "limit_kw", "rte_pct", "rate_cents")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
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
        peak0 = vals[0]
        for v in vals[1:]:
            if v > peak0:
                peak0 = v
        peak = 0
        for load in vals:
            grid = load
            if load > lim:
                need = load - lim
                avail = soc - lo
                dis = need if need < p else p
                if avail < dis:
                    dis = avail
                if dis > 0:
                    soc -= dis
                    grid = load - dis
            elif load < lim:
                head = lim - load
                room = hi - soc
                if room > 0 and head > 0:
                    c = p if p < head else head
                    mc = u.div_he(room * 100, rte)
                    if mc < c:
                        c = mc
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

    def render_bim(tid, d, u):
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
                if om.strip() == "":
                    mo += 1
                    bad = True
                if un.strip() == "":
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

    def render_bio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("area_sf", "ponding_in", "soil_depth_in", "soil_void_pct",
               "soil_ksat_x100", "stone_depth_in", "stone_void_pct", "wqv_in")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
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
        adequate = storage >= wqv_cf
        draw_ok = draw <= 4800
        return {"task_id": tid, "status": "valid", "wqv_cf": wqv_cf,
                "storage_cf": storage, "margin_cf": storage - wqv_cf,
                "drawdown_hours_x100": draw, "adequate": adequate,
                "drawdown_ok": draw_ok, "compliant": adequate and draw_ok}

    def render_boma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "method" not in d or d["method"] is None or d["method"] == "":
            return u.need(tid, ["method"])
        meth = d["method"]
        if not isinstance(meth, str) or meth not in ("A", "B"):
            return u.inv(tid, "BAD_METHOD")
        has_j = "polys" in d and d["polys"] is not None
        has_c = "polys_csv" in d and d["polys_csv"] is not None
        if not has_j and not has_c:
            return u.need(tid, ["polys"])
        roles = ("suite", "floor_common", "service", "vertical")
        rows = []
        if has_j:
            raw = d["polys"]
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "BAD_POLYS")
            for r in raw:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "BAD_POLYS")
                pid, role, area = r[0], r[1], r[2]
                if not isinstance(pid, str) or pid == "":
                    return u.inv(tid, "BAD_POLYS")
                if not isinstance(role, str) or role not in roles:
                    return u.inv(tid, "BAD_ROLE")
                ar = u.int_in(area, 1, 100000000)
                if ar is None:
                    return u.inv(tid, "BAD_POLYS")
                rows.append((role, ar))
        else:
            raw = d["polys_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            pr = u.parse_csv(raw, ("poly", "role", "area_sf"), max_rows=50)
            if pr is None or len(pr) == 0:
                return u.inv(tid, "BAD_CSV")
            if isinstance(pr[0], list) and len(pr[0]) == 3 and pr[0][0] == "poly":
                pr = pr[1:]
            if len(pr) == 0:
                return u.inv(tid, "BAD_CSV")
            for r in pr:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "BAD_CSV")
                if not isinstance(r[0], str) or r[0] == "":
                    return u.inv(tid, "BAD_CSV")
                if r[1] not in roles:
                    return u.inv(tid, "BAD_ROLE")
                ar = u.csv_int(r[2], 1, 100000000)
                if ar is None:
                    return u.inv(tid, "BAD_CSV")
                rows.append((r[1], ar))
        suites = [a for role, a in rows if role == "suite"]
        usable = sum(suites)
        common = sum(a for role, a in rows if role == "floor_common")
        service = sum(a for role, a in rows if role == "service")
        vertical = sum(a for role, a in rows if role == "vertical")
        if usable <= 0:
            return u.inv(tid, "NO_SUITE")
        n = len(suites)
        gross = usable + common + service + vertical
        if meth == "A":
            lf = u.div_he(gross * 10000, usable)
            rs = [(a * gross) // usable for a in suites]
            rem = gross - sum(rs)
            i = 0
            while rem > 0:
                rs[i % n] += 1
                rem -= 1
                i += 1
            rentable = sum(rs)
        else:
            lf = u.div_he((usable + common) * 10000, usable)
            cf = [(a * common) // usable for a in suites]
            rem = common - sum(cf)
            i = 0
            while rem > 0:
                cf[i % n] += 1
                rem -= 1
                i += 1
            base = [suites[k] + cf[k] for k in range(n)]
            sv = service + vertical
            den = usable + common
            ss = [(b * sv) // den for b in base]
            rem = sv - sum(ss)
            i = 0
            while rem > 0:
                ss[i % n] += 1
                rem -= 1
                i += 1
            rs = [base[k] + ss[k] for k in range(n)]
            rentable = sum(rs)
        return {"task_id": tid, "status": "valid", "suite_count": n,
                "usable_total": usable, "common_total": common,
                "service_total": service, "vertical_total": vertical,
                "gross_total": gross, "load_factor_x10000": lf,
                "rentable_total": rentable, "tieout": rentable == gross}

    RENDER_FNS = {
        "mfg-belt-chain-drive-center-sf": render_belt,
        "mfg-bess-peak-shaving-dispatch": render_bess,
        "mfg-bim-lod-parameter-audit": render_bim,
        "mfg-bioretention-permeable-draw": render_bio,
        "mfg-boma-office-ru-load-calc": render_boma,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_cobie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("fac", "floors", "spaces", "types", "comps", "systems", "dates")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        fac = u.str_id(d["fac"])
        if fac is None:
            return u.inv(tid, "bad_input")
        floors = d["floors"]
        if not isinstance(floors, list):
            return u.inv(tid, "bad_input")
        flset = set()
        for x in floors:
            y = u.str_id(x)
            if y is None or y in flset:
                return u.inv(tid, "bad_input")
            flset.add(y)
        types = d["types"]
        if not isinstance(types, list):
            return u.inv(tid, "bad_input")
        tset = set()
        for x in types:
            y = u.str_id(x)
            if y is None or y in tset:
                return u.inv(tid, "bad_input")
            tset.add(y)
        spaces = d["spaces"]
        if not isinstance(spaces, list):
            return u.inv(tid, "bad_input")
        spset = set()
        for x in spaces:
            if not isinstance(x, str) or x.count(":") != 1:
                return u.inv(tid, "bad_input")
            a, b = x.split(":")
            a = u.str_id(a)
            b = u.str_id(b)
            if a is None or b is None or a in spset or b not in flset:
                return u.inv(tid, "bad_input")
            spset.add(a)
        comps = d["comps"]
        if not isinstance(comps, list):
            return u.inv(tid, "bad_input")
        cset = set()
        for x in comps:
            if not isinstance(x, str) or x.count(":") != 1:
                return u.inv(tid, "bad_input")
            a, b = x.split(":")
            a = u.str_id(a)
            b = u.str_id(b)
            if a is None or b is None or a in cset or b not in tset:
                return u.inv(tid, "bad_input")
            cset.add(a)
        systems = d["systems"]
        if not isinstance(systems, list):
            return u.inv(tid, "bad_input")
        sysset = set()
        for x in systems:
            if not isinstance(x, str) or x.count(":") != 1:
                return u.inv(tid, "bad_input")
            a, b = x.split(":")
            a = u.str_id(a)
            b = u.str_id(b)
            if a is None or b is None or a in sysset or b not in cset:
                return u.inv(tid, "bad_input")
            sysset.add(a)
        dates = d["dates"]
        if not isinstance(dates, list):
            return u.inv(tid, "bad_input")
        dcount = 0
        maxord = 0
        for x in dates:
            dt = u.parse_date(x)
            if dt is None:
                return u.inv(tid, "bad_input")
            dcount += 1
            o = dt.toordinal()
            if o > maxord:
                maxord = o
        return {
            "task_id": tid, "status": "valid", "facility_len": len(fac),
            "floors": len(flset), "spaces": len(spset), "types": len(tset),
            "comps": len(cset), "systems": len(sysset), "dates": dcount,
            "max_date_ord": maxord,
        }

    def fn_render_composite(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("L", "s", "ts", "fc", "fy", "d", "asc", "fu", "n", "Mu")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        L = u.int_in(d["L"], 1, 100000)
        s = u.int_in(d["s"], 1, 100000)
        ts = u.int_in(d["ts"], 1, 100)
        fc = u.int_in(d["fc"], 500, 20000)
        fy = u.int_in(d["fy"], 20, 150)
        dd = u.int_in(d["d"], 1, 1000)
        asc = u.int_in(d["asc"], 1, 100000)
        fu = u.int_in(d["fu"], 20, 150)
        n = u.int_in(d["n"], 1, 100000)
        mu = u.int_in(d["Mu"], 0, 10000000)
        if None in (L, s, ts, fc, fy, dd, asc, fu, n, mu):
            return u.inv(tid, "bad_input")
        be = min(u.div_he(L, 4), s)
        ec = 57000 * math.isqrt(fc)
        root = math.isqrt(fc * ec)
        qn_nom = u.div_he(asc * root, 2000)
        qn_cap = u.div_he(3 * asc * fu, 4)
        qn = min(qn_nom, qn_cap)
        qtotal = n * qn
        den = u.div_he(85 * fc * be, 100)
        if den <= 0:
            return u.inv(tid, "bad_input")
        a_milli = u.div_he(qtotal * 1000, den)
        lever = u.div_he(dd * 1000, 2) + ts * 1000 - u.div_he(a_milli, 2)
        mn_lb_in = u.div_he(qtotal * lever, 1000)
        phi_lb_in = u.div_he(9 * mn_lb_in, 10)
        phi_kip_ft = u.div_he(phi_lb_in, 12000)
        return {
            "task_id": tid, "status": "valid", "b_eff_in": be, "qn_lb": qn,
            "a_milli": a_milli, "phi_mn_kip_ft": phi_kip_ft, "ok": phi_kip_ft >= mu,
        }

    def fn_render_compressor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("ps", "pd", "kx", "N", "eff", "q", "tin")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        ps = u.int_in(d["ps"], 1, 10000)
        pd = u.int_in(d["pd"], 1, 10000)
        kx = u.int_in(d["kx"], 110, 170)
        N = u.int_in(d["N"], 1, 10)
        eff = u.int_in(d["eff"], 30, 100)
        q = u.int_in(d["q"], 1, 1000000)
        tin = u.int_in(d["tin"], -100, 2000)
        if None in (ps, pd, kx, N, eff, q, tin) or pd <= ps:
            return u.inv(tid, "bad_input")

        def iroot(x, k):
            if x < 2:
                return x
            lo, hi = 1, 1
            while pow(hi, k) <= x:
                hi *= 2
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if pow(mid, k) <= x:
                    lo = mid
                else:
                    hi = mid
            return lo

        num = u.div_he(pd * (1000 ** N), ps)
        rp_m = iroot(num, N)
        y_m = iroot(pow(rp_m, kx - 100) * (1000 ** 100), kx)
        tin_r = tin + 460
        delta_r = u.div_he(tin_r * (y_m - 1000), 10 * eff)
        out_r = tin_r + delta_r
        tout_f = out_r - 460
        cooler_each = u.div_he(q * delta_r * 1080, 1000)
        cooler_total = cooler_each * (N - 1)
        dp = pd - ps
        kw = u.div_he(q * dp * 144 * 7457, 3300000 * eff)
        return {
            "task_id": tid, "status": "valid", "rp_milli": rp_m, "y_milli": y_m,
            "tout_f": tout_f, "cooler_btu_hr": cooler_total, "shaft_kw": kw,
        }

    def fn_render_valve(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("p1", "p2", "pv", "pc", "sg", "fl", "cvr", "q")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        p1 = u.int_in(d["p1"], 1, 100000)
        p2 = u.int_in(d["p2"], 1, 100000)
        pv = u.int_in(d["pv"], 0, 100000)
        pc = u.int_in(d["pc"], 1, 100000)
        sg = u.int_in(d["sg"], 100, 3000)
        fl = u.int_in(d["fl"], 50, 100)
        cvr = u.int_in(d["cvr"], 1, 100000)
        q = u.int_in(d["q"], 1, 1000000)
        if None in (p1, p2, pv, pc, sg, fl, cvr, q) or p2 >= p1 or pv >= pc or pv >= p1:
            return u.inv(tid, "bad_input")
        ffsq = math.isqrt(u.div_he(pv * 1000000, pc))
        ff = 960 - u.div_he(280 * ffsq, 1000)
        term = p1 * 1000 - u.div_he(ff * pv, 1000)
        dp_choked = u.div_he(fl * fl * term, 10000)
        dp_actual = (p1 - p2) * 1000
        if dp_choked <= 0:
            return u.inv(tid, "bad_input")
        choked = dp_actual > dp_choked
        eff_dp = min(dp_actual, dp_choked)
        if eff_dp <= 0:
            return u.inv(tid, "bad_input")
        root = math.isqrt(u.div_he(sg * 1000000, eff_dp))
        cv_x100 = u.div_he(q * root, 10)
        sigma_x100 = u.div_he((p1 - pv) * 100, p1 - p2)
        stroke_pct = u.div_he(cv_x100, cvr)
        return {
            "task_id": tid, "status": "valid", "dp_choked_milli": dp_choked,
            "cv_x100": cv_x100, "choked": choked, "sigma_x100": sigma_x100,
            "stroke_pct": stroke_pct, "ok": stroke_pct <= 90,
        }

    def fn_render_tower(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("heat", "rng", "coc", "drift", "wb", "hrs")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        heat = u.int_in(d["heat"], 1000, 1000000000000)
        rng = u.int_in(d["rng"], 1, 100)
        coc = u.int_in(d["coc"], 101, 1000)
        drift = u.int_in(d["drift"], 0, 1000)
        wb = u.int_in(d["wb"], -100, 150)
        hrs = u.int_in(d["hrs"], 1, 8784)
        if None in (heat, rng, coc, drift, wb, hrs):
            return u.inv(tid, "bad_input")
        gpm = u.div_he(heat, 500 * rng)
        e_milli = u.div_he(8 * gpm * rng, 10)
        d_milli = u.div_he(gpm * drift, 100)
        b_milli = u.div_he(e_milli * 100, coc - 100)
        makeup_milli = e_milli + d_milli + b_milli
        annual = u.div_he(makeup_milli * 60 * 24 * hrs, 1000)
        return {
            "task_id": tid, "status": "valid", "gpm": gpm,
            "e_gpm_milli": e_milli, "d_gpm_milli": d_milli,
            "b_gpm_milli": b_milli, "makeup_gpm_milli": makeup_milli,
            "annual_gal": annual, "wb_f": wb,
        }

    RENDER_FNS = {
        "mfg-cobie-fm-handover-fk-qa": fn_render_cobie,
        "mfg-composite-deck-beam-studs": fn_render_composite,
        "mfg-compressor-multistage-tdis": fn_render_compressor,
        "mfg-control-valve-cv-cavitation": fn_render_valve,
        "mfg-cooling-tower-makeup-evap": fn_render_tower,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
