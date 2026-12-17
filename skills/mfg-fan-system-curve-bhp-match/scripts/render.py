#!/usr/bin/env python3
"""Deterministic renderer for mfg-fan-system-curve-bhp-match."""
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
        raise ValueError("zero denominator")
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
  "mfg-fan-system-curve-bhp-match": "mfg-fan-system-curve-bhp-match",
  "mfg-fema-floodway-cutfill-comp": "mfg-fema-floodway-cutfill-comp",
  "mfg-fgi-healthcare-room-ach-qa": "mfg-fgi-healthcare-room-ach-qa",
  "mfg-fgi-stc-nc-acoustic-audit": "mfg-fgi-stc-nc-acoustic-audit",
  "mfg-flash-rachford-rice-vle": "mfg-flash-rachford-rice-vle",
  "mfg-pv-dc-ac-clipping-yield": "mfg-pv-dc-ac-clipping-yield",
  "mfg-rational-stormwater-runoff": "mfg-rational-stormwater-runoff",
  "mfg-relay-tcc-cti-coordination": "mfg-relay-tcc-cti-coordination",
  "mfg-retaining-wall-sliding-ot-sf": "mfg-retaining-wall-sliding-ot-sf",
  "mfg-rigid-concrete-pavement-slab": "mfg-rigid-concrete-pavement-slab",
  "mfg-scs-cn-runoff-tc-hydrograph": "mfg-scs-cn-runoff-tc-hydrograph",
  "mfg-seepage-flownet-piping-filter": "mfg-seepage-flownet-piping-filter",
  "mfg-shaft-fatigue-goodman-crit": "mfg-shaft-fatigue-goodman-crit",
  "mfg-sheet-index-keynote-crossref": "mfg-sheet-index-keynote-crossref",
  "mfg-site-lighting-bug-trespass": "mfg-site-lighting-bug-trespass",
  "mfg-vertical-parabolic-curve-ssd": "mfg-vertical-parabolic-curve-ssd",
  "mfg-wall-thermal-mass-decrement": "mfg-wall-thermal-mass-decrement",
  "mfg-wall-vapor-dewpoint-profile": "mfg-wall-vapor-dewpoint-profile",
  "mfg-webster-signal-timing-ped": "mfg-webster-signal-timing-ped",
  "mfg-wind-weibull-betz-aep-calc": "mfg-wind-weibull-betz-aep-calc"
}
REQ_FIELDS = {
  "mfg-fan-system-curve-bhp-match": [
    "curve",
    "k",
    "dens_pct",
    "eff_pct"
  ],
  "mfg-fema-floodway-cutfill-comp": [
    "bfe_in",
    "freeboard_in",
    "finish_floor_in"
  ],
  "mfg-fgi-healthcare-room-ach-qa": [
    "room_type",
    "area_sqft",
    "total_ach",
    "outdoor_ach",
    "pressure"
  ],
  "mfg-fgi-stc-nc-acoustic-audit": [
    "min_stc",
    "max_nc"
  ],
  "mfg-flash-rachford-rice-vle": [
    "z",
    "k_milli"
  ],
  "mfg-pv-dc-ac-clipping-yield": [
    "dc_kw",
    "ac_kw",
    "coeff_bp",
    "loss_bp"
  ],
  "mfg-rational-stormwater-runoff": [
    "subbasins",
    "tc_min",
    "tiers"
  ],
  "mfg-relay-tcc-cti-coordination": [
    "up_curve",
    "dn_curve",
    "up_pickup",
    "dn_pickup",
    "up_td",
    "dn_td",
    "fault_max",
    "fault_min"
  ],
  "mfg-retaining-wall-sliding-ot-sf": [
    "h_in",
    "b_in",
    "t_in",
    "toe_in",
    "stem_in",
    "phi_deg",
    "gs_pcf",
    "gc_pcf",
    "mu_bp"
  ],
  "mfg-rigid-concrete-pavement-slab": [
    "esal",
    "k_pci",
    "ec_psi",
    "sc_psi",
    "slab_len_in",
    "slab_wid_in"
  ],
  "mfg-scs-cn-runoff-tc-hydrograph": [
    "hsg",
    "land_use",
    "area_ac",
    "P_hundredths",
    "flow_len_ft",
    "slope_permille",
    "surface"
  ],
  "mfg-seepage-flownet-piping-filter": [
    "k",
    "H",
    "nf",
    "nd",
    "Le",
    "Gs",
    "e",
    "fs",
    "d15s",
    "d85s",
    "d15f",
    "d85f"
  ],
  "mfg-shaft-fatigue-goodman-crit": [
    "Sut",
    "Sy",
    "ka",
    "kb",
    "kc",
    "kd",
    "ke",
    "Ma",
    "Mm",
    "Ta",
    "Tm",
    "d",
    "Kt",
    "q"
  ],
  "mfg-sheet-index-keynote-crossref": [
    "sheets",
    "details",
    "legend",
    "callouts",
    "keynotes"
  ],
  "mfg-site-lighting-bug-trespass": [
    "lz",
    "bug_b",
    "bug_u",
    "bug_g",
    "tresp"
  ],
  "mfg-vertical-parabolic-curve-ssd": [
    "g1",
    "g2",
    "st",
    "el",
    "v"
  ],
  "mfg-wall-thermal-mass-decrement": [
    "t1",
    "k1",
    "d1",
    "c1",
    "t2",
    "k2",
    "d2",
    "c2"
  ],
  "mfg-wall-vapor-dewpoint-profile": [
    "r1",
    "p1",
    "r2",
    "p2",
    "r3",
    "p3",
    "ti",
    "to",
    "hi",
    "ho"
  ],
  "mfg-webster-signal-timing-ped": [
    "v1",
    "v2",
    "s1",
    "s2",
    "l",
    "sp",
    "w",
    "wd"
  ],
  "mfg-wind-weibull-betz-aep-calc": [
    "k",
    "c",
    "hr",
    "hh",
    "al",
    "ci",
    "vr",
    "co",
    "pkw",
    "d",
    "rho"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-fan-system-curve-bhp-match": [
    "curve",
    "dens_pct",
    "eff_pct",
    "k"
  ],
  "mfg-fema-floodway-cutfill-comp": [
    "bfe_in",
    "finish_floor_in",
    "freeboard_in",
    "stages",
    "stages_csv"
  ],
  "mfg-fgi-healthcare-room-ach-qa": [
    "area_sqft",
    "outdoor_ach",
    "pressure",
    "room_type",
    "total_ach"
  ],
  "mfg-fgi-stc-nc-acoustic-audit": [
    "max_nc",
    "min_stc",
    "walls",
    "walls_csv"
  ],
  "mfg-flash-rachford-rice-vle": [
    "k_milli",
    "z"
  ],
  "mfg-pv-dc-ac-clipping-yield": [
    "ac_kw",
    "coeff_bp",
    "dc_kw",
    "hourly",
    "hourly_csv",
    "loss_bp"
  ],
  "mfg-rational-stormwater-runoff": [
    "subbasins",
    "tc_min",
    "tiers"
  ],
  "mfg-relay-tcc-cti-coordination": [
    "dn_curve",
    "dn_pickup",
    "dn_td",
    "fault_max",
    "fault_min",
    "up_curve",
    "up_pickup",
    "up_td"
  ],
  "mfg-retaining-wall-sliding-ot-sf": [
    "b_in",
    "gc_pcf",
    "gs_pcf",
    "h_in",
    "mu_bp",
    "phi_deg",
    "stem_in",
    "t_in",
    "toe_in"
  ],
  "mfg-rigid-concrete-pavement-slab": [
    "ec_psi",
    "esal",
    "k_pci",
    "sc_psi",
    "slab_len_in",
    "slab_wid_in"
  ],
  "mfg-scs-cn-runoff-tc-hydrograph": [
    "P_hundredths",
    "area_ac",
    "flow_len_ft",
    "hsg",
    "land_use",
    "slope_permille",
    "surface"
  ],
  "mfg-seepage-flownet-piping-filter": [
    "Gs",
    "H",
    "Le",
    "d15f",
    "d15s",
    "d85f",
    "d85s",
    "e",
    "fs",
    "k",
    "nd",
    "nf"
  ],
  "mfg-shaft-fatigue-goodman-crit": [
    "Kt",
    "Ma",
    "Mm",
    "Sut",
    "Sy",
    "Ta",
    "Tm",
    "d",
    "ka",
    "kb",
    "kc",
    "kd",
    "ke",
    "q"
  ],
  "mfg-sheet-index-keynote-crossref": [
    "callouts",
    "details",
    "keynotes",
    "legend",
    "sheets"
  ],
  "mfg-site-lighting-bug-trespass": [
    "bug_b",
    "bug_g",
    "bug_u",
    "lz",
    "tresp"
  ],
  "mfg-vertical-parabolic-curve-ssd": [
    "el",
    "g1",
    "g2",
    "st",
    "v"
  ],
  "mfg-wall-thermal-mass-decrement": [
    "c1",
    "c2",
    "d1",
    "d2",
    "k1",
    "k2",
    "t1",
    "t2"
  ],
  "mfg-wall-vapor-dewpoint-profile": [
    "hi",
    "ho",
    "p1",
    "p2",
    "p3",
    "r1",
    "r2",
    "r3",
    "ti",
    "to"
  ],
  "mfg-webster-signal-timing-ped": [
    "l",
    "s1",
    "s2",
    "sp",
    "v1",
    "v2",
    "w",
    "wd"
  ],
  "mfg-wind-weibull-betz-aep-calc": [
    "al",
    "c",
    "ci",
    "co",
    "d",
    "hh",
    "hr",
    "k",
    "pkw",
    "rho",
    "vr"
  ]
}.items()}
CSV_MODES = {
  "mfg-fema-floodway-cutfill-comp": [
    "stages",
    "stages_csv"
  ],
  "mfg-fgi-stc-nc-acoustic-audit": [
    "walls",
    "walls_csv"
  ],
  "mfg-pv-dc-ac-clipping-yield": [
    "hourly",
    "hourly_csv"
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
    def render_fan(tid, d, u):
        from fractions import Fraction
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("curve", "k", "dens_pct", "eff_pct")
        missing = [f for f in req if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        curve = d.get("curve")
        if not isinstance(curve, list) or len(curve) < 2:
            return u.inv(tid, "bad_curve")
        pts = []
        for item in curve:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_curve")
            q = u.int_in(item.get("q"), 0, 1000000)
            p = u.int_in(item.get("p"), 0, 1000000)
            if q is None or p is None:
                return u.inv(tid, "bad_curve")
            pts.append((q, p))
        for i in range(1, len(pts)):
            if pts[i][0] <= pts[i - 1][0]:
                return u.inv(tid, "curve_not_sorted")
        k = u.int_in(d.get("k"), 1, 1000000000)
        dens = u.int_in(d.get("dens_pct"), 50, 120)
        eff = u.int_in(d.get("eff_pct"), 1, 100)
        if k is None:
            return u.inv(tid, "bad_k")
        if dens is None:
            return u.inv(tid, "bad_dens_pct")
        if eff is None:
            return u.inv(tid, "bad_eff_pct")

        def fan_at(q):
            for i in range(len(pts) - 1):
                q1, p1 = pts[i]
                q2, p2 = pts[i + 1]
                if q1 <= q <= q2:
                    if q == q2:
                        return Fraction(p2)
                    return Fraction(p1) + Fraction(p2 - p1, q2 - q1) * (q - q1)
            return None

        def gap(q):
            return fan_at(q) - Fraction(k * dens * q * q, 100000000)

        qmin = pts[0][0]
        qmax = pts[-1][0]
        if gap(qmin) <= 0 or gap(qmax) >= 0:
            return u.inv(tid, "no_operating_point")
        lo, hi = qmin, qmax
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if gap(mid) >= 0:
                lo = mid
            else:
                hi = mid
        qop = lo
        pop = u.div_he(k * qop * qop * dens, 100000000)
        bhp_milli = u.div_he(qop * pop * 1000, 6356 * eff)
        static_eff = 0
        if bhp_milli > 0:
            static_eff = u.div_he(qop * pop * 1000, 6356 * bhp_milli)
        return {
            "task_id": tid,
            "status": "valid",
            "q_cfm": qop,
            "p_centi_wg": pop,
            "bhp_milli": bhp_milli,
            "static_eff_pct": static_eff,
        }

    def render_flood(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("bfe_in", "freeboard_in", "finish_floor_in")
        missing = [f for f in req if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        bfe = u.int_in(d.get("bfe_in"), 0, 100000)
        fb = u.int_in(d.get("freeboard_in"), 0, 10000)
        ff = u.int_in(d.get("finish_floor_in"), 0, 100000)
        if bfe is None:
            return u.inv(tid, "bad_bfe_in")
        if fb is None:
            return u.inv(tid, "bad_freeboard_in")
        if ff is None:
            return u.inv(tid, "bad_finish_floor_in")
        if d.get("stages") is None and d.get("stages_csv") is None:
            return u.need(tid, ["stages"])
        rows_in = []
        if d.get("stages_csv") is not None:
            raw = d.get("stages_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_stages_csv")
            rows = u.parse_csv(raw, ("stage", "fill", "cut"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_stages_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) < 3:
                    return u.inv(tid, "bad_stages")
                s = u.csv_int(row[0], 1, 50)
                f = u.csv_int(row[1], 0, 1000000000)
                c = u.csv_int(row[2], 0, 1000000000)
                if s is None or f is None or c is None:
                    return u.inv(tid, "bad_stages")
                rows_in.append((s, f, c))
        else:
            stages = d.get("stages")
            if not isinstance(stages, list) or len(stages) < 1:
                return u.inv(tid, "bad_stages")
            for item in stages:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_stages")
                s = u.int_in(item.get("stage"), 1, 50)
                f = u.int_in(item.get("fill"), 0, 1000000000)
                c = u.int_in(item.get("cut"), 0, 1000000000)
                if s is None or f is None or c is None:
                    return u.inv(tid, "bad_stages")
                rows_in.append((s, f, c))
        if len(rows_in) < 1:
            return u.inv(tid, "bad_stages")
        if ff < bfe + fb:
            return u.inv(tid, "finish_floor_below_bfe_freeboard")
        cum_fill = 0
        cum_cut = 0
        min_net = None
        for s, f, c in rows_in:
            cum_fill += f
            cum_cut += c
            net = cum_cut - cum_fill
            if min_net is None or net < min_net:
                min_net = net
            if net < 0:
                return u.inv(tid, "comp_cut_below_fill")
        return {
            "task_id": tid,
            "status": "valid",
            "freeboard_margin_in": ff - (bfe + fb),
            "min_net_cut": min_net,
            "stages_checked": len(rows_in),
        }

    def render_room(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("room_type", "area_sqft", "total_ach", "outdoor_ach", "pressure")
        missing = [f for f in req if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        room = u.str_id(d.get("room_type"), cap=80)
        if room is None:
            return u.inv(tid, "bad_room_type")
        if room not in ("OR", "ICU", "ISO"):
            return u.inv(tid, "unknown_room_type")
        area = u.int_in(d.get("area_sqft"), 1, 1000000)
        total = u.int_in(d.get("total_ach"), 1, 100)
        outdoor = u.int_in(d.get("outdoor_ach"), 0, 100)
        pressure = u.str_id(d.get("pressure"), cap=80)
        if area is None:
            return u.inv(tid, "bad_area_sqft")
        if total is None:
            return u.inv(tid, "bad_total_ach")
        if outdoor is None:
            return u.inv(tid, "bad_outdoor_ach")
        if pressure is None:
            return u.inv(tid, "bad_pressure")
        if pressure not in ("positive", "negative", "neutral"):
            return u.inv(tid, "bad_pressure")
        rules = {
            "OR": (400, 20, 4, "positive"),
            "ICU": (100, 12, 2, "positive"),
            "ISO": (120, 12, 2, "negative"),
        }
        min_area, min_total, min_outdoor, req_pressure = rules[room]
        if area < min_area:
            return u.inv(tid, "area_below_min")
        if total < min_total:
            return u.inv(tid, "total_ach_below_min")
        if outdoor < min_outdoor:
            return u.inv(tid, "outdoor_ach_below_min")
        if pressure != req_pressure:
            return u.inv(tid, "pressure_mismatch")
        return {
            "task_id": tid,
            "status": "valid",
            "min_area_sqft": min_area,
            "min_total_ach": min_total,
            "min_outdoor_ach": min_outdoor,
            "pressure_required": req_pressure,
        }

    def render_acoustic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("min_stc", "max_nc")
        missing = [f for f in req if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        min_stc = u.int_in(d.get("min_stc"), 45, 55)
        max_nc = u.int_in(d.get("max_nc"), 15, 60)
        if min_stc is None:
            return u.inv(tid, "bad_min_stc")
        if max_nc is None:
            return u.inv(tid, "bad_max_nc")
        if d.get("walls") is None and d.get("walls_csv") is None:
            return u.need(tid, ["walls"])
        walls = []
        if d.get("walls_csv") is not None:
            raw = d.get("walls_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_walls_csv")
            rows = u.parse_csv(raw, ("stc", "nc"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_walls_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) < 2:
                    return u.inv(tid, "bad_walls")
                s = u.csv_int(row[0], 20, 80)
                n = u.csv_int(row[1], 15, 60)
                if s is None or n is None:
                    return u.inv(tid, "bad_walls")
                walls.append((s, n))
        else:
            items = d.get("walls")
            if not isinstance(items, list) or len(items) < 1:
                return u.inv(tid, "bad_walls")
            for item in items:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_walls")
                s = u.int_in(item.get("stc"), 20, 80)
                n = u.int_in(item.get("nc"), 15, 60)
                if s is None or n is None:
                    return u.inv(tid, "bad_walls")
                walls.append((s, n))
        if len(walls) < 1:
            return u.inv(tid, "bad_walls")
        min_stc_margin = None
        min_nc_margin = None
        for s, n in walls:
            sm = s - min_stc
            nm = max_nc - n
            if min_stc_margin is None or sm < min_stc_margin:
                min_stc_margin = sm
            if min_nc_margin is None or nm < min_nc_margin:
                min_nc_margin = nm
            if sm < 0:
                return u.inv(tid, "stc_below_required")
            if nm < 0:
                return u.inv(tid, "nc_above_limit")
        return {
            "task_id": tid,
            "status": "valid",
            "min_stc_margin": min_stc_margin,
            "min_nc_margin": min_nc_margin,
            "walls_checked": len(walls),
        }

    def render_flash(tid, d, u):
        from fractions import Fraction
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("z", "k_milli")
        missing = [f for f in req if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        zs_raw = d.get("z")
        ks_raw = d.get("k_milli")
        if not isinstance(zs_raw, list) or len(zs_raw) < 2:
            return u.inv(tid, "bad_z")
        if not isinstance(ks_raw, list) or len(ks_raw) < 2:
            return u.inv(tid, "bad_k_milli")
        if len(zs_raw) != len(ks_raw):
            return u.inv(tid, "length_mismatch")
        zs = []
        ks = []
        for v in zs_raw:
            x = u.int_in(v, 1, 1000)
            if x is None:
                return u.inv(tid, "bad_z")
            zs.append(x)
        for v in ks_raw:
            x = u.int_in(v, 1, 100000)
            if x is None:
                return u.inv(tid, "bad_k_milli")
            ks.append(x)
        sum_z = sum(zs)
        f0 = Fraction(0)
        f1 = Fraction(0)
        for z, km in zip(zs, ks):
            f0 += Fraction(z * (km - 1000), sum_z * 1000)
            f1 += Fraction(z * (km - 1000), sum_z * km)
        if f0 <= 0 or f1 >= 0:
            return u.inv(tid, "not_two_phase")

        def rr(beta):
            total = Fraction(0)
            for z, km in zip(zs, ks):
                kf = Fraction(km, 1000)
                total += Fraction(z, sum_z) * (kf - 1) / (1 + beta * (kf - 1))
            return total

        lo = Fraction(0)
        hi = Fraction(1)
        for _ in range(80):
            mid = (lo + hi) / 2
            if rr(mid) > 0:
                lo = mid
            else:
                hi = mid
        beta = (lo + hi) / 2
        x_ppm = []
        y_ppm = []
        for z, km in zip(zs, ks):
            kf = Fraction(km, 1000)
            xf = Fraction(z, sum_z) / (1 + beta * (kf - 1))
            yf = kf * xf
            x_ppm.append(u.div_he(xf.numerator * 1000000, xf.denominator))
            y_ppm.append(u.div_he(yf.numerator * 1000000, yf.denominator))
        x_ppm[-1] += 1000000 - sum(x_ppm)
        y_ppm[-1] += 1000000 - sum(y_ppm)
        beta_ppm = u.div_he(beta.numerator * 1000000, beta.denominator)
        return {
            "task_id": tid,
            "status": "valid",
            "beta_ppm": beta_ppm,
            "x_ppm": x_ppm,
            "y_ppm": y_ppm,
            "x_sum_ppm": 1000000,
            "y_sum_ppm": 1000000,
        }

    RENDER_FNS = {
        "mfg-fan-system-curve-bhp-match": render_fan,
        "mfg-fema-floodway-cutfill-comp": render_flood,
        "mfg-fgi-healthcare-room-ach-qa": render_room,
        "mfg-fgi-stc-nc-acoustic-audit": render_acoustic,
        "mfg-flash-rachford-rice-vle": render_flash,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_pv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("dc_kw", "ac_kw", "coeff_bp", "loss_bp")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        dc = u.int_in(d.get("dc_kw"), 1, 10000000)
        ac = u.int_in(d.get("ac_kw"), 1, 10000000)
        coeff = u.int_in(d.get("coeff_bp"), -1000, 1000)
        loss = u.int_in(d.get("loss_bp"), 0, 5000)
        if dc is None or ac is None or coeff is None or loss is None:
            return u.inv(tid, "invalid_input")
        rows = []
        if d.get("hourly") is not None:
            raw_rows = d.get("hourly")
            if not isinstance(raw_rows, (list, tuple)) or not (1 <= len(raw_rows) <= 50):
                return u.inv(tid, "invalid_input")
            for row in raw_rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "invalid_input")
                poa = u.int_in(row[0], 0, 2000)
                tc = u.int_in(row[1], -50, 100)
                if poa is None or tc is None:
                    return u.inv(tid, "invalid_input")
                rows.append((poa, tc))
        elif d.get("hourly_csv") is not None:
            raw_csv = d.get("hourly_csv")
            if not isinstance(raw_csv, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw_csv, ("poa_wm2", "temp_c"), max_rows=50)
            if parsed is None or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "invalid_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "invalid_input")
                poa = u.csv_int(row[0], 0, 2000)
                tc = u.csv_int(row[1], -50, 100)
                if poa is None or tc is None:
                    return u.inv(tid, "invalid_input")
                rows.append((poa, tc))
        else:
            return u.need(tid, ["hourly"])
        den = 1000 * 10000 * 10000
        sum_clip = 0
        sum_all = 0
        for poa, tc in rows:
            f = 10000 + coeff * (tc - 25)
            if f < 0:
                f = 0
            num = dc * poa * f * (10000 - loss)
            cap = ac * den
            sum_all += num
            sum_clip += num if num <= cap else cap
        kwh = u.div_he(sum_clip, den)
        unclipped_kwh = u.div_he(sum_all, den)
        return {"task_id": tid, "status": "valid", "kwh": kwh, "clipped_kwh": unclipped_kwh - kwh}

    def fn_render_rational(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("subbasins", "tc_min", "tiers")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        tc = u.int_in(d.get("tc_min"), 1, 10000)
        subs = d.get("subbasins")
        tiers = d.get("tiers")
        if tc is None or not isinstance(subs, (list, tuple)) or not (1 <= len(subs) <= 20):
            return u.inv(tid, "invalid_input")
        if not isinstance(tiers, (list, tuple)) or not (1 <= len(tiers) <= 10):
            return u.inv(tid, "invalid_input")
        sum_area = 0
        sum_ac = 0
        for pair in subs:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                return u.inv(tid, "invalid_input")
            area = u.int_in(pair[0], 1, 10000000)
            c_bp = u.int_in(pair[1], 0, 10000)
            if area is None or c_bp is None:
                return u.inv(tid, "invalid_input")
            sum_area += area
            sum_ac += area * c_bp
        c_avg_bp = u.div_he(sum_ac, sum_area)
        q_out = []
        for pair in tiers:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                return u.inv(tid, "invalid_input")
            a = u.int_in(pair[0], 1, 10000000)
            b = u.int_in(pair[1], 0, 10000)
            if a is None or b is None:
                return u.inv(tid, "invalid_input")
            den = 10000 * 43560 * 100 * (tc + b)
            q_out.append(u.div_he(sum_ac * a * 100, den))
        return {"task_id": tid, "status": "valid", "c_avg_bp": c_avg_bp, "q_cfs_centi": q_out}

    def fn_render_relay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("up_curve", "dn_curve", "up_pickup", "dn_pickup", "up_td", "dn_td", "fault_max", "fault_min")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        uc = u.int_in(d.get("up_curve"), 1, 3)
        dc = u.int_in(d.get("dn_curve"), 1, 3)
        up = u.int_in(d.get("up_pickup"), 1, 100000)
        dp = u.int_in(d.get("dn_pickup"), 1, 100000)
        utd = u.int_in(d.get("up_td"), 1, 2000)
        dtd = u.int_in(d.get("dn_td"), 1, 2000)
        fmax = u.int_in(d.get("fault_max"), 1, 200000)
        fmin = u.int_in(d.get("fault_min"), 1, 200000)
        if None in (uc, dc, up, dp, utd, dtd, fmax, fmin):
            return u.inv(tid, "invalid_input")
        if fmax < fmin:
            return u.inv(tid, "invalid_input")
        res = {"task_id": tid, "status": "valid"}
        all_ok = True
        for label, amps in (("max", fmax), ("min", fmin)):
            times = []
            for curve, pickup, td in ((uc, up, utd), (dc, dp, dtd)):
                if curve == 1:
                    a_bp, b_bp, p = 515, 1140, 1
                elif curve == 2:
                    a_bp, b_bp, p = 196100, 4910, 2
                else:
                    a_bp, b_bp, p = 282000, 1217, 2
                if amps <= pickup:
                    return u.inv(tid, "invalid_input")
                ip_p = pickup ** p
                i_p = amps ** p
                den = i_p - ip_p
                num = td * (a_bp * ip_p + b_bp * den)
                times.append((num, 10000 * den))
            un, ud = times[0]
            dn, dd = times[1]
            res[label + "_up_ms"] = u.div_he(un, ud)
            res[label + "_dn_ms"] = u.div_he(dn, dd)
            diff_num = un * dd - dn * ud
            diff_den = ud * dd
            if diff_num >= 0:
                res[label + "_cti_ms"] = u.div_he(diff_num, diff_den)
            else:
                res[label + "_cti_ms"] = -u.div_he(-diff_num, diff_den)
            if diff_num < 300 * diff_den:
                all_ok = False
        res["cti_ok"] = all_ok
        return res

    def fn_render_retwall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("h_in", "b_in", "t_in", "toe_in", "stem_in", "phi_deg", "gs_pcf", "gc_pcf", "mu_bp")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        vals = {}
        for k, lo, hi in (
            ("h_in", 12, 2000), ("b_in", 12, 2000), ("t_in", 1, 200),
            ("toe_in", 0, 2000), ("stem_in", 1, 500), ("phi_deg", 0, 44),
            ("gs_pcf", 50, 200), ("gc_pcf", 50, 300), ("mu_bp", 0, 10000),
        ):
            v = u.int_in(d.get(k), lo, hi)
            if v is None:
                return u.inv(tid, "invalid_input")
            vals[k] = v
        h = vals["h_in"]; b = vals["b_in"]; t = vals["t_in"]
        toe = vals["toe_in"]; stem = vals["stem_in"]; phi = vals["phi_deg"]
        gs = vals["gs_pcf"]; gc = vals["gc_pcf"]; mu = vals["mu_bp"]
        heel = b - toe - stem
        if heel <= 0 or t >= h:
            return u.inv(tid, "invalid_input")
        S = 1000000000
        x = phi * 17453293
        xx = x * x
        term = x
        total = x
        n = 1
        while n <= 8:
            term = -(term * xx) // (S * S * (2 * n) * (2 * n + 1))
            total += term
            n += 1
        sin_bp = (total * 10000) // S
        if sin_bp < 0:
            sin_bp = 0
        if sin_bp > 9999:
            sin_bp = 9999
        ka_bp = ((10000 - sin_bp) * 10000) // (10000 + sin_bp)
        kp_bp = ((10000 + sin_bp) * 10000) // (10000 - sin_bp)
        if ka_bp <= 0:
            return u.inv(tid, "invalid_input")
        w_num = gc * (b * t + stem * h) + gs * heel * h
        mr_num = gc * b * b * t + gc * stem * h * (2 * toe + stem) + gs * heel * h * (2 * toe + 2 * stem + heel)
        den_ot = ka_bp * gs * h * h * (h + 3 * t)
        den_slide = ka_bp * gs * h * h
        fs_ot_centi = u.div_he(3000000 * mr_num, den_ot)
        fs_slide_centi = u.div_he(200 * mu * w_num, den_slide)
        mnet_num = 30000 * mr_num - den_ot
        e_num = b * 60000 * w_num - 2 * mnet_num
        e_den = 120000 * w_num
        middle_third = (6 * abs(e_num) <= b * e_den)
        q_num = w_num * (b * e_den + 6 * abs(e_num))
        q_den = 12 * b * b * e_den
        q_max_psf = u.div_he(q_num, q_den)
        pass_ot = (30000 * mr_num >= 2 * den_ot)
        pass_slide = (4 * mu * w_num >= 3 * den_slide)
        return {
            "task_id": tid, "status": "valid", "ka_bp": ka_bp, "kp_bp": kp_bp,
            "fs_ot_centi": fs_ot_centi, "fs_slide_centi": fs_slide_centi,
            "q_max_psf": q_max_psf, "middle_third": middle_third,
            "ok": bool(pass_ot and pass_slide and middle_third),
        }

    def fn_render_slab(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("esal", "k_pci", "ec_psi", "sc_psi", "slab_len_in", "slab_wid_in")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        esal = u.int_in(d.get("esal"), 1, 1000000000)
        k = u.int_in(d.get("k_pci"), 50, 1000)
        ec = u.int_in(d.get("ec_psi"), 1000000, 10000000)
        sc = u.int_in(d.get("sc_psi"), 300, 1500)
        slen = u.int_in(d.get("slab_len_in"), 60, 300)
        swid = u.int_in(d.get("slab_wid_in"), 60, 300)
        if None in (esal, k, ec, sc, slen, swid):
            return u.inv(tid, "invalid_input")
        demand = esal * 4000000000 // ec
        d_in = None
        for cand in range(4, 41):
            if sc * k * cand * cand * cand * 100 >= demand:
                d_in = cand
                break
        if d_in is None:
            return u.inv(tid, "invalid_input")
        x = (ec * d_in * d_in * d_in * 1000000000000) // (12 * k)
        lk_milli = math.isqrt(math.isqrt(x))
        if lk_milli <= 0:
            return u.inv(tid, "invalid_input")
        ratio_milli = u.div_he(slen * 1000000, lk_milli)
        dowel_ok = (1000 * slen <= 5 * lk_milli)
        aspect_ok = (4 * max(slen, swid) <= 5 * min(slen, swid))
        return {
            "task_id": tid, "status": "valid", "d_in": d_in,
            "lk_milli": lk_milli, "l_over_lk_milli": ratio_milli,
            "dowel_ok": dowel_ok, "aspect_ok": aspect_ok,
            "ok": bool(dowel_ok and aspect_ok),
        }

    RENDER_FNS = {
        "mfg-pv-dc-ac-clipping-yield": fn_render_pv,
        "mfg-rational-stormwater-runoff": fn_render_rational,
        "mfg-relay-tcc-cti-coordination": fn_render_relay,
        "mfg-retaining-wall-sliding-ot-sf": fn_render_retwall,
        "mfg-rigid-concrete-pavement-slab": fn_render_slab,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_scs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("hsg", "land_use", "area_ac", "P_hundredths", "flow_len_ft", "slope_permille", "surface")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
        if miss:
            return u.need(tid, miss)
        hsg = u.str_id(d.get("hsg"))
        land = u.str_id(d.get("land_use"))
        surface = u.str_id(d.get("surface"))
        if hsg not in ("A", "B", "C", "D"):
            return u.inv(tid, "bad_hsg")
        if land not in ("woods", "pasture", "rowcrop", "impervious"):
            return u.inv(tid, "bad_land_use")
        if surface not in ("paved", "unpaved"):
            return u.inv(tid, "bad_surface")
        area = u.int_in(d.get("area_ac"), 1, 100000)
        if area is None:
            return u.inv(tid, "bad_area_ac")
        P = u.int_in(d.get("P_hundredths"), 0, 2000)
        if P is None:
            return u.inv(tid, "bad_P")
        L = u.int_in(d.get("flow_len_ft"), 1, 10000)
        if L is None:
            return u.inv(tid, "bad_flow_len")
        s = u.int_in(d.get("slope_permille"), 1, 500)
        if s is None:
            return u.inv(tid, "bad_slope")
        table = {
            ("A", "woods"): 30, ("B", "woods"): 55, ("C", "woods"): 70, ("D", "woods"): 77,
            ("A", "pasture"): 49, ("B", "pasture"): 69, ("C", "pasture"): 79, ("D", "pasture"): 84,
            ("A", "rowcrop"): 67, ("B", "rowcrop"): 78, ("C", "rowcrop"): 85, ("D", "rowcrop"): 89,
        }
        cn = 98 if land == "impervious" else table[(hsg, land)]
        S = u.div_he(100000, cn) - 1000
        Ia = u.div_he(S, 5)
        if P <= Ia:
            Q = 0
        else:
            Q = u.div_he((P - Ia) * (P - Ia), P + S - Ia)
        vol = u.div_he(Q * area * 363, 10)
        import math
        sp = math.isqrt(s * 1000000000)
        k = 203282 if surface == "paved" else 161345
        tc = u.div_he(L * 1000000000000, 3600 * k * sp)
        return {
            "task_id": tid, "status": "valid", "cn": cn, "s_hundredths": S,
            "ia_hundredths": Ia, "q_hundredths": Q, "runoff_vol_cf": vol,
            "tc_hundredths_hr": tc,
        }

    def fn_render_seepage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("k", "H", "nf", "nd", "Le", "Gs", "e", "fs", "d15s", "d85s", "d15f", "d85f")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
        if miss:
            return u.need(tid, miss)
        rng = {
            "k": (1, 10000000), "H": (1, 100000), "nf": (1, 1000), "nd": (1, 10000),
            "Le": (1, 100000), "Gs": (1001, 3000), "e": (1, 5000), "fs": (1000, 10000),
            "d15s": (1, 10000000), "d85s": (1, 10000000), "d15f": (1, 10000000), "d85f": (1, 10000000),
        }
        v = {}
        for name in req:
            x = u.int_in(d.get(name), rng[name][0], rng[name][1])
            if x is None:
                return u.inv(tid, "bad_" + name)
            v[name] = x
        q = u.div_he(v["k"] * v["H"] * v["nf"], v["nd"])
        i_exit = u.div_he(v["H"] * 1000000, v["nd"] * v["Le"])
        i_crit = u.div_he((v["Gs"] - 1000) * 1000000, 1000 + v["e"])
        i_allow = u.div_he(i_crit * 1000, v["fs"])
        heave_ok = i_exit * v["fs"] <= i_crit * 1000
        filter_ok = (v["d15f"] <= 4 * v["d85s"]) and (v["d15f"] >= 4 * v["d15s"]) and (v["d85f"] >= 4 * v["d15s"])
        return {
            "task_id": tid, "status": "valid", "q": q, "i_exit": i_exit, "i_crit": i_crit,
            "i_allow": i_allow, "heave_ok": heave_ok, "filter_ok": filter_ok,
            "ok": heave_ok and filter_ok,
        }

    def fn_render_shaft(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("Sut", "Sy", "ka", "kb", "kc", "kd", "ke", "Ma", "Mm", "Ta", "Tm", "d", "Kt", "q")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
        if miss:
            return u.need(tid, miss)
        rng = {
            "Sut": (100, 3000), "Sy": (100, 3000), "ka": (1, 2000), "kb": (1, 2000),
            "kc": (1, 2000), "kd": (1, 2000), "ke": (1, 2000), "Ma": (0, 1000000),
            "Mm": (0, 1000000), "Ta": (0, 1000000), "Tm": (0, 1000000), "d": (1, 1000),
            "Kt": (1000, 5000), "q": (0, 1000),
        }
        v = {}
        for name in req:
            x = u.int_in(d.get(name), rng[name][0], rng[name][1])
            if x is None:
                return u.inv(tid, "bad_" + name)
            v[name] = x
        Se_prime = u.div_he(v["Sut"], 2) if v["Sut"] <= 1400 else 700
        Se = u.div_he(Se_prime * v["ka"] * v["kb"] * v["kc"] * v["kd"] * v["ke"], 1000000000000000)
        Kf = 1000 + u.div_he(v["q"] * (v["Kt"] - 1000), 1000)
        d3 = v["d"] ** 3
        sa_b = u.div_he(Kf * 32 * v["Ma"] * 113 * 1000000, 355 * d3)
        sm_b = u.div_he(Kf * 32 * v["Mm"] * 113 * 1000000, 355 * d3)
        ta_t = u.div_he(Kf * 16 * v["Ta"] * 113 * 1000000, 355 * d3)
        tm_t = u.div_he(Kf * 16 * v["Tm"] * 113 * 1000000, 355 * d3)
        import math
        sa_eq = math.isqrt(sa_b * sa_b + 3 * ta_t * ta_t)
        sm_eq = math.isqrt(sm_b * sm_b + 3 * tm_t * tm_t)
        den = sa_eq * v["Sut"] + sm_eq * Se
        if den <= 0:
            return u.inv(tid, "no_load")
        sf_milli = u.div_he(1000000000 * Se * v["Sut"], den)
        return {
            "task_id": tid, "status": "valid", "se": Se, "kf_milli": Kf,
            "sa_eq": sa_eq, "sm_eq": sm_eq, "sf_milli": sf_milli,
            "sf_ok": sf_milli >= 1500,
        }

    def fn_render_xref(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("sheets", "details", "legend", "callouts", "keynotes")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in req:
            raw = d.get(k)
            if not isinstance(raw, list):
                return u.inv(tid, "bad_" + k)
            out = []
            for x in raw:
                if not isinstance(x, str):
                    return u.inv(tid, "bad_elem_" + k)
                s = u.str_id(x)
                if s is None:
                    return u.inv(tid, "bad_elem_" + k)
                out.append(s)
            vals[k] = out

        def parse_ref(tok):
            parts = tok.split("/")
            if len(parts) != 2:
                return None
            a = parts[0].strip()
            b = parts[1].strip()
            if not a or not b:
                return None
            return (a, b)

        sheets = set(vals["sheets"])
        details = set()
        for tok in vals["details"]:
            pr = parse_ref(tok)
            if pr is None:
                return u.inv(tid, "bad_detail_ref")
            details.add(pr)
        legend = set(vals["legend"])
        missing_callouts = []
        for tok in vals["callouts"]:
            pr = parse_ref(tok)
            if pr is None:
                return u.inv(tid, "bad_callout_ref")
            if pr not in details or pr[1] not in sheets:
                missing_callouts.append(tok)
        missing_keynotes = []
        for tok in vals["keynotes"]:
            pr = parse_ref(tok)
            if pr is None:
                return u.inv(tid, "bad_keynote_ref")
            if pr[0] not in legend or pr[1] not in sheets:
                missing_keynotes.append(tok)
        return {
            "task_id": tid, "status": "valid",
            "callouts_ok": not missing_callouts,
            "keynotes_ok": not missing_keynotes,
            "all_ok": not missing_callouts and not missing_keynotes,
            "missing_callouts": sorted(set(missing_callouts)),
            "missing_keynotes": sorted(set(missing_keynotes)),
        }

    def fn_render_lighting(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("lz", "bug_b", "bug_u", "bug_g", "tresp")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
        if miss:
            return u.need(tid, miss)
        lz = u.str_id(d.get("lz"))
        if lz not in ("LZ0", "LZ1", "LZ2", "LZ3", "LZ4"):
            return u.inv(tid, "bad_lz")
        b = u.int_in(d.get("bug_b"), 0, 9)
        if b is None:
            return u.inv(tid, "bad_bug_b")
        uu = u.int_in(d.get("bug_u"), 0, 9)
        if uu is None:
            return u.inv(tid, "bad_bug_u")
        g = u.int_in(d.get("bug_g"), 0, 9)
        if g is None:
            return u.inv(tid, "bad_bug_g")
        tr = u.int_in(d.get("tresp"), 0, 10000)
        if tr is None:
            return u.inv(tid, "bad_tresp")
        limits = {
            "LZ0": (0, 0, 0, 1), "LZ1": (1, 1, 1, 10), "LZ2": (2, 2, 2, 20),
            "LZ3": (5, 4, 4, 50), "LZ4": (9, 9, 9, 100),
        }
        lb, lu, lg, cap = limits[lz]
        bug_ok = b <= lb and uu <= lu and g <= lg
        tresp_ok = tr <= cap
        return {
            "task_id": tid, "status": "valid", "bug_ok": bug_ok,
            "trespass_ok": tresp_ok, "ok": bug_ok and tresp_ok,
            "cap_hundredths": cap,
        }

    RENDER_FNS = {
        "mfg-scs-cn-runoff-tc-hydrograph": fn_render_scs,
        "mfg-seepage-flownet-piping-filter": fn_render_seepage,
        "mfg-shaft-fatigue-goodman-crit": fn_render_shaft,
        "mfg-sheet-index-keynote-crossref": fn_render_xref,
        "mfg-site-lighting-bug-trespass": fn_render_lighting,
    }
    return RENDER_FNS


def _init_b3():
    def render_vc(tid, d, u):
        req = ("g1", "g2", "st", "el", "v")
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        g1 = u.int_in(d["g1"], -15, 15)
        g2 = u.int_in(d["g2"], -15, 15)
        st = u.int_in(d["st"], 0, 1000000)
        el = u.int_in(d["el"], -1000, 100000)
        v = u.int_in(d["v"], 20, 80)
        if g1 is None or g2 is None or st is None or el is None or v is None or g1 == g2:
            return u.inv(tid, "BAD_INPUT")
        crest = {20: 7, 25: 12, 30: 19, 35: 29, 40: 44, 45: 61, 50: 84, 55: 114, 60: 151, 65: 193, 70: 247, 75: 312, 80: 384}
        sag = {20: 26, 25: 37, 30: 49, 35: 64, 40: 79, 45: 96, 50: 115, 55: 136, 60: 157, 65: 181, 70: 206, 75: 234, 80: 262}
        if v not in crest:
            return u.inv(tid, "BAD_INPUT")
        A = g2 - g1
        AA = A if A >= 0 else -A
        K = crest[v] if A < 0 else sag[v]
        L = ((K * AA + 49) // 50) * 50
        if L < 50:
            L = 50
        half = L // 2
        if st < half:
            return u.inv(tid, "BAD_INPUT")
        pvc = st - half
        pvt = st + half
        pvc_el = el * 100 - g1 * half
        pvt_el = el * 100 + g2 * half
        tp = 0
        hlst = None
        if g1 * g2 <= 0:
            den = g2 - g1
            x = u.div_he(-g1 * L, den)
            if 0 <= x <= L:
                tp = 1 if den < 0 else -1
                hlst = pvc + x
        g25 = g1 * 100 + u.div_he((g2 - g1) * 2500, L)
        g50 = g1 * 100 + u.div_he((g2 - g1) * 5000, L)
        return {"task_id": tid, "status": "valid", "A": AA, "K": K, "L": L, "pvc": pvc, "pvt": pvt, "pvc_el_x100": pvc_el, "pvt_el_x100": pvt_el, "tp": tp, "hl_st": hlst, "g25_x100": g25, "g50_x100": g50}

    def render_wt(tid, d, u):
        req = ("t1", "k1", "d1", "c1", "t2", "k2", "d2", "c2")
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        from math import isqrt
        t1 = u.int_in(d["t1"], 1, 1000)
        k1 = u.int_in(d["k1"], 10, 1000000)
        d1 = u.int_in(d["d1"], 10, 20000)
        c1 = u.int_in(d["c1"], 100, 5000)
        t2 = u.int_in(d["t2"], 1, 1000)
        k2 = u.int_in(d["k2"], 10, 1000000)
        d2 = u.int_in(d["d2"], 10, 20000)
        c2 = u.int_in(d["c2"], 100, 5000)
        if None in (t1, k1, d1, c1, t2, k2, d2, c2):
            return u.inv(tid, "BAD_INPUT")
        rm = u.div_he(t1 * 1000, k1) + u.div_he(t2 * 1000, k2)
        cx = d1 * c1 * t1 + d2 * c2 * t2
        if rm <= 0 or cx <= 0:
            return u.inv(tid, "BAD_INPUT")
        xfp = u.div_he(6283186 * rm * cx, 86400000000)
        yfp = u.div_he(xfp, 2)
        den = isqrt(10 ** 12 + yfp * yfp)
        dec = u.div_he(u.div_he(10 ** 12, den), 1000)
        z = yfp
        if z >= 1000000:
            iv = u.div_he(10 ** 12, z)
            av = u.div_he(785398 * iv, 1000000) + u.div_he(273000 * iv * (1000000 - iv), 10 ** 12)
            at = 1570796 - av
        else:
            at = u.div_he(785398 * z, 1000000) + u.div_he(273000 * z * (1000000 - z), 10 ** 12)
        lag = u.div_he(1440 * at, 6283185)
        return {"task_id": tid, "status": "valid", "r_x1000": rm, "c_x1000": cx, "dec_x1000": dec, "lag_min": lag}

    def render_wv(tid, d, u):
        req = ("r1", "p1", "r2", "p2", "r3", "p3", "ti", "to", "hi", "ho")
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        r1 = u.int_in(d["r1"], 1, 100000)
        p1 = u.int_in(d["p1"], 1, 100000)
        r2 = u.int_in(d["r2"], 1, 100000)
        p2 = u.int_in(d["p2"], 1, 100000)
        r3 = u.int_in(d["r3"], 1, 100000)
        p3 = u.int_in(d["p3"], 1, 100000)
        ti = u.int_in(d["ti"], -40, 50)
        to = u.int_in(d["to"], -40, 50)
        hi = u.int_in(d["hi"], 1, 100)
        ho = u.int_in(d["ho"], 1, 100)
        if None in (r1, p1, r2, p2, r3, p3, ti, to, hi, ho):
            return u.inv(tid, "BAD_INPUT")
        def expp(x):
            t = 1000000
            s = 1000000
            for n in range(1, 60):
                t = u.div_he(t * x, n * 1000000)
                if t == 0:
                    break
                s += t
            return s
        def psat(tx):
            if tx >= 0:
                x = u.div_he(17625 * tx * 1000000, 1000 * (tx + 24304))
                return u.div_he(61094 * expp(x), 1000000)
            x = u.div_he(22587 * tx * 1000000, 1000 * (tx + 27386))
            return u.div_he(61121 * u.div_he(10 ** 12, expp(-x)), 1000000)
        rt = r1 + r2 + r3
        ts = [ti * 100, ti * 100 + u.div_he((to - ti) * 100 * r1, rt), ti * 100 + u.div_he((to - ti) * 100 * (r1 + r2), rt), to * 100]
        pss = [psat(x) for x in ts]
        pvin = u.div_he(pss[0] * hi, 100)
        pvout = u.div_he(pss[3] * ho, 100)
        a1 = p2 * p3
        a2 = p1 * p3
        a3 = p1 * p2
        ssum = a1 + a2 + a3
        pvs = [pvin, pvin + u.div_he((pvout - pvin) * a1, ssum), pvin + u.div_he((pvout - pvin) * (a1 + a2), ssum), pvout]
        marg = [pss[i] - pvs[i] for i in range(4)]
        return {"task_id": tid, "status": "valid", "t_x100": ts, "ps_x100": pss, "pv_x100": pvs, "min_margin_x100": min(marg), "ok": all(x > 0 for x in marg)}

    def render_ws(tid, d, u):
        req = ("v1", "v2", "s1", "s2", "l", "sp", "w", "wd")
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        v1 = u.int_in(d["v1"], 1, 5000)
        v2 = u.int_in(d["v2"], 1, 5000)
        s1 = u.int_in(d["s1"], 100, 5000)
        s2 = u.int_in(d["s2"], 100, 5000)
        l = u.int_in(d["l"], 0, 120)
        sp = u.int_in(d["sp"], 15, 80)
        w = u.int_in(d["w"], 20, 300)
        wd = u.int_in(d["wd"], 10, 300)
        if None in (v1, v2, s1, s2, l, sp, w, wd):
            return u.inv(tid, "BAD_INPUT")
        den = s1 * s2
        num = v1 * s2 + v2 * s1
        if num >= den or num <= 0:
            return u.inv(tid, "BAD_INPUT")
        yk = u.div_he(num * 1000, den)
        c10 = u.div_he((3 * l + 10) * den * 10, 2 * (den - num))
        tg = c10 - l * 10
        if tg <= 0:
            return u.inv(tid, "BAD_INPUT")
        g1 = u.div_he(tg * (v1 * s2), num)
        g2 = tg - g1
        yl = 10 + u.div_he(sp * 11, 15)
        ar = u.div_he((w + 20) * 75, sp * 11)
        ped = u.div_he(wd * 20, 7)
        return {"task_id": tid, "status": "valid", "y_x1000": yk, "c_x10": c10, "green_total_x10": tg, "g1_x10": g1, "g2_x10": g2, "yellow_x10": yl, "allred_x10": ar, "ped_x10": ped}

    def render_ww(tid, d, u):
        req = ("k", "c", "hr", "hh", "al", "ci", "vr", "co", "pkw", "d", "rho")
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        k = u.int_in(d["k"], 1, 4)
        c = u.int_in(d["c"], 10, 150)
        hr = u.int_in(d["hr"], 10, 100)
        hh = u.int_in(d["hh"], 10, 150)
        al = u.int_in(d["al"], 5, 40)
        ci = u.int_in(d["ci"], 10, 100)
        vr = u.int_in(d["vr"], 20, 200)
        co = u.int_in(d["co"], 30, 300)
        pkw = u.int_in(d["pkw"], 1, 20000)
        dm = u.int_in(d["d"], 10, 200)
        rho = u.int_in(d["rho"], 900, 1400)
        if None in (k, c, hr, hh, al, ci, vr, co, pkw, dm, rho):
            return u.inv(tid, "BAD_INPUT")
        if not (ci < vr <= co):
            return u.inv(tid, "BAD_INPUT")
        denom = rho * 31416 * dm * dm * vr * vr * vr
        cp = u.div_he(pkw * 8 * 10 ** 13 * 1000, denom)
        if cp > 593:
            return u.inv(tid, "BAD_INPUT")
        def expp(x):
            t = 1000000
            s = 1000000
            for n in range(1, 60):
                t = u.div_he(t * x, n * 1000000)
                if t == 0:
                    break
                s += t
            return s
        r = u.div_he(hh * 1000000, hr)
        y = u.div_he((r - 1000000) * 1000000, r + 1000000)
        y2 = u.div_he(y * y, 1000000)
        term = y
        total = 0
        for n in range(1, 60, 2):
            total += u.div_he(term, n)
            term = u.div_he(term * y2, 1000000)
            if term == 0:
                break
        lnr = 2 * total
        efp = u.div_he(al * lnr, 100)
        if efp >= 0:
            fac = expp(efp)
        else:
            fac = u.div_he(10 ** 12, expp(-efp))
        ch = u.div_he(c * fac, 1000000)
        if ch <= 0:
            return u.inv(tid, "BAD_INPUT")
        vmax = max(3 * ch, co)
        vmax = ((vmax + 9) // 10) * 10
        ck = ch ** k
        def eneg(v):
            z = u.div_he((v ** k) * 1000000, ck)
            if z > 20000000:
                return 0
            return u.div_he(10 ** 12, expp(z))
        energy = 0
        for v0 in range(0, vmax, 10):
            v1 = v0 + 10
            vm = v0 + 5
            pr = eneg(v0) - eneg(v1)
            if pr <= 0:
                continue
            if vm < ci or vm > co:
                p = 0
            elif vm <= vr:
                p = u.div_he(pkw * 100 * (vm - ci) ** 3, (vr - ci) ** 3)
            else:
                p = pkw * 100
            energy += p * pr
        aep = u.div_he(8760 * energy, 10 ** 11)
        cf = u.div_he(energy, 100000 * pkw)
        return {"task_id": tid, "status": "valid", "c_hub_x10": ch, "shear_x1000": u.div_he(fac, 1000), "cp_x1000": cp, "aep_mwh": aep, "cf_x1000": cf}

    RENDER_FNS = {
        "mfg-vertical-parabolic-curve-ssd": render_vc,
        "mfg-wall-thermal-mass-decrement": render_wt,
        "mfg-wall-vapor-dewpoint-profile": render_wv,
        "mfg-webster-signal-timing-ped": render_ws,
        "mfg-wind-weibull-betz-aep-calc": render_ww,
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
