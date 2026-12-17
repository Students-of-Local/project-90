#!/usr/bin/env python3
"""Deterministic renderer for mfg-coil-spring-wahl-stress."""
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
  "mfg-coil-spring-wahl-stress": "mfg-coil-spring-wahl-stress",
  "mfg-colorimetry-delta-e-2000": "mfg-colorimetry-delta-e-2000",
  "mfg-compressed-air-leak-loss": "mfg-compressed-air-leak-loss",
  "mfg-conformal-coat-keepout-qa": "mfg-conformal-coat-keepout-qa",
  "mfg-control-plan-pfmea-tieout": "mfg-control-plan-pfmea-tieout",
  "mfg-conveyor-throughput-torque": "mfg-conveyor-throughput-torque",
  "mfg-coproduct-yield-cost-split": "mfg-coproduct-yield-cost-split",
  "mfg-counterfeit-as6081-screen": "mfg-counterfeit-as6081-screen",
  "mfg-coupon-ksigma-tolerance-qa": "mfg-coupon-ksigma-tolerance-qa",
  "mfg-diecast-clamp-tonnage-qa": "mfg-diecast-clamp-tonnage-qa",
  "mfg-ipc2152-trace-ampacity": "mfg-ipc2152-trace-ampacity",
  "mfg-ipc2221-creepage-clearance": "mfg-ipc2221-creepage-clearance",
  "mfg-ipc600-annular-ring-check": "mfg-ipc600-annular-ring-check",
  "mfg-iso14644-cleanroom-class": "mfg-iso14644-cleanroom-class",
  "mfg-iso286-hole-shaft-fit-calc": "mfg-iso286-hole-shaft-fit-calc",
  "mfg-step-ap214-tree-unit-qa": "mfg-step-ap214-tree-unit-qa",
  "mfg-stl-3mf-manifold-check": "mfg-stl-3mf-manifold-check",
  "mfg-surface-roughness-ra-rz": "mfg-surface-roughness-ra-rz",
  "mfg-takt-line-balance-yamazumi": "mfg-takt-line-balance-yamazumi",
  "mfg-thermoform-draw-ratio-calc": "mfg-thermoform-draw-ratio-calc"
}
REQ_FIELDS = {
  "mfg-coil-spring-wahl-stress": [
    "wire_dia_um",
    "mean_dia_um",
    "active_coils",
    "load_n",
    "g_mpa",
    "compressed_height_um",
    "allowable_mpa"
  ],
  "mfg-colorimetry-delta-e-2000": [
    "std_l",
    "std_a",
    "std_b",
    "sample_l",
    "sample_a",
    "sample_b",
    "tol_de_x100"
  ],
  "mfg-compressed-air-leak-loss": [
    "line_psi",
    "compressor_kw_per_100cfm",
    "cost_cents_per_kwh",
    "hours_per_year",
    "leaks"
  ],
  "mfg-conformal-coat-keepout-qa": [
    "coating_type",
    "thickness_mils_x10",
    "coated_zones"
  ],
  "mfg-control-plan-pfmea-tieout": [
    "chars"
  ],
  "mfg-conveyor-throughput-torque": [
    "belt_speed_fpm",
    "part_pitch_in",
    "part_mass_lb",
    "incline_pct",
    "friction_permille",
    "drive_efficiency_pct"
  ],
  "mfg-coproduct-yield-cost-split": [
    "batch_cost_cents",
    "method",
    "p1_weight_lb",
    "p1_nrv_cents",
    "p2_weight_lb",
    "p2_nrv_cents"
  ],
  "mfg-counterfeit-as6081-screen": [
    "date_code_a",
    "date_code_b",
    "acetone_wipe",
    "xray_bondwire",
    "solderability"
  ],
  "mfg-coupon-ksigma-tolerance-qa": [
    "lsl",
    "confidence_pct"
  ],
  "mfg-diecast-clamp-tonnage-qa": [
    "projected_area_in2",
    "cavity_pressure_psi",
    "clamp_tons",
    "shot_volume_cm3",
    "sleeve_dia_mm",
    "sleeve_len_mm",
    "biscuit_mm"
  ],
  "mfg-ipc2152-trace-ampacity": [
    "trace_width_mil",
    "copper_oz",
    "delta_t_c",
    "trace_length_mm",
    "current_ma"
  ],
  "mfg-ipc2221-creepage-clearance": [
    "table"
  ],
  "mfg-ipc600-annular-ring-check": [
    "ipc_class",
    "padstacks"
  ],
  "mfg-iso14644-cleanroom-class": [
    "iso_class"
  ],
  "mfg-iso286-hole-shaft-fit-calc": [
    "nominal_mm",
    "fit"
  ],
  "mfg-step-ap214-tree-unit-qa": [
    "length_unit",
    "entity_count",
    "assembly_nodes",
    "leaf_parts",
    "bom_leaves",
    "bbox_x",
    "bbox_y",
    "bbox_z"
  ],
  "mfg-stl-3mf-manifold-check": [
    "unit",
    "vertices",
    "edges",
    "triangles",
    "boundary_edges",
    "nonmanifold_edges",
    "signed_volume_um3",
    "bbox_x",
    "bbox_y",
    "bbox_z"
  ],
  "mfg-surface-roughness-ra-rz": [
    "ra_pm",
    "process"
  ],
  "mfg-takt-line-balance-yamazumi": [
    "demand_units",
    "available_s",
    "elems"
  ],
  "mfg-thermoform-draw-ratio-calc": [
    "surface_mm2",
    "footprint_mm2",
    "gauge_um",
    "spec_um",
    "corner_pct"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-coil-spring-wahl-stress": [
    "active_coils",
    "allowable_mpa",
    "compressed_height_um",
    "g_mpa",
    "load_n",
    "mean_dia_um",
    "wire_dia_um"
  ],
  "mfg-colorimetry-delta-e-2000": [
    "sample_a",
    "sample_b",
    "sample_l",
    "std_a",
    "std_b",
    "std_l",
    "tol_de_x100"
  ],
  "mfg-compressed-air-leak-loss": [
    "compressor_kw_per_100cfm",
    "cost_cents_per_kwh",
    "hours_per_year",
    "leaks",
    "leaks_csv",
    "line_psi"
  ],
  "mfg-conformal-coat-keepout-qa": [
    "coated_zones",
    "coating_type",
    "thickness_mils_x10"
  ],
  "mfg-control-plan-pfmea-tieout": [
    "chars",
    "chars_csv"
  ],
  "mfg-conveyor-throughput-torque": [
    "belt_speed_fpm",
    "drive_efficiency_pct",
    "friction_permille",
    "incline_pct",
    "part_mass_lb",
    "part_pitch_in"
  ],
  "mfg-coproduct-yield-cost-split": [
    "batch_cost_cents",
    "method",
    "p1_nrv_cents",
    "p1_weight_lb",
    "p2_nrv_cents",
    "p2_weight_lb"
  ],
  "mfg-counterfeit-as6081-screen": [
    "acetone_wipe",
    "date_code_a",
    "date_code_b",
    "prior_gate",
    "solderability",
    "xray_bondwire"
  ],
  "mfg-coupon-ksigma-tolerance-qa": [
    "confidence_pct",
    "lsl",
    "readings",
    "readings_csv"
  ],
  "mfg-diecast-clamp-tonnage-qa": [
    "biscuit_mm",
    "cavity_pressure_psi",
    "clamp_tons",
    "projected_area_in2",
    "shot_volume_cm3",
    "sleeve_dia_mm",
    "sleeve_len_mm"
  ],
  "mfg-ipc2152-trace-ampacity": [
    "copper_oz",
    "current_ma",
    "delta_t_c",
    "trace_length_mm",
    "trace_width_mil"
  ],
  "mfg-ipc2221-creepage-clearance": [
    "pairs",
    "pairs_csv",
    "table"
  ],
  "mfg-ipc600-annular-ring-check": [
    "ipc_class",
    "padstacks"
  ],
  "mfg-iso14644-cleanroom-class": [
    "iso_class",
    "samples",
    "samples_csv"
  ],
  "mfg-iso286-hole-shaft-fit-calc": [
    "fit",
    "nominal_mm"
  ],
  "mfg-step-ap214-tree-unit-qa": [
    "assembly_nodes",
    "bbox_x",
    "bbox_y",
    "bbox_z",
    "bom_leaves",
    "entity_count",
    "leaf_parts",
    "length_unit"
  ],
  "mfg-stl-3mf-manifold-check": [
    "bbox_x",
    "bbox_y",
    "bbox_z",
    "boundary_edges",
    "edges",
    "nonmanifold_edges",
    "signed_volume_um3",
    "triangles",
    "unit",
    "vertices"
  ],
  "mfg-surface-roughness-ra-rz": [
    "process",
    "ra_pm"
  ],
  "mfg-takt-line-balance-yamazumi": [
    "available_s",
    "demand_units",
    "elems"
  ],
  "mfg-thermoform-draw-ratio-calc": [
    "corner_pct",
    "footprint_mm2",
    "gauge_um",
    "spec_um",
    "surface_mm2"
  ]
}.items()}
CSV_MODES = {
  "mfg-compressed-air-leak-loss": [
    "leaks",
    "leaks_csv"
  ],
  "mfg-control-plan-pfmea-tieout": [
    "chars",
    "chars_csv"
  ],
  "mfg-coupon-ksigma-tolerance-qa": [
    "readings",
    "readings_csv"
  ],
  "mfg-ipc2221-creepage-clearance": [
    "pairs",
    "pairs_csv"
  ],
  "mfg-iso14644-cleanroom-class": [
    "samples",
    "samples_csv"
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
    from datetime import date

    def fn_render_coil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"wire_dia_um", "mean_dia_um", "active_coils", "load_n", "g_mpa", "compressed_height_um", "allowable_mpa"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("wire_dia_um", "mean_dia_um", "active_coils", "load_n", "g_mpa", "compressed_height_um", "allowable_mpa")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        bounds = {"wire_dia_um": (10, 50000), "mean_dia_um": (100, 1000000), "active_coils": (1, 1000), "load_n": (1, 1000000), "g_mpa": (1000, 200000), "compressed_height_um": (100, 10000000), "allowable_mpa": (1, 5000)}
        v = {}
        for k, (lo, hi) in bounds.items():
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_value")
            v[k] = x
        w, D, Na, F, G = v["wire_dia_um"], v["mean_dia_um"], v["active_coils"], v["load_n"], v["g_mpa"]
        Hc, allow = v["compressed_height_um"], v["allowable_mpa"]
        if D <= w:
            return u.inv(tid, "invalid_value")
        C = u.div_he(100 * D, w)
        kw_num = (4 * D - w) * 1000 * D + 615 * w * (4 * D - 4 * w)
        kw_den = (4 * D - 4 * w) * 1000 * D
        kw = u.div_he(kw_num * 10000, kw_den)
        rate = u.div_he(G * w ** 4, 8 * D ** 3 * Na * 1000)
        hs = w * (Na + 2)
        stress = u.div_he(kw * 8 * F * D * 113 * 1000000 * 100, 10000 * 355 * w ** 3)
        ok = (hs < Hc) and (stress <= allow * 100)
        return {"task_id": tid, "status": "valid", "spring_index_c_x100": C, "wahl_kw_x10000": kw, "rate_n_per_mm": rate, "solid_height_um": hs, "stress_mpa_x100": stress, "ok": ok}

    def fn_render_lab(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"std_l", "std_a", "std_b", "sample_l", "sample_a", "sample_b", "tol_de_x100"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("std_l", "std_a", "std_b", "sample_l", "sample_a", "sample_b", "tol_de_x100")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        bounds = {"std_l": (0, 10000), "std_a": (-12800, 12800), "std_b": (-12800, 12800), "sample_l": (0, 10000), "sample_a": (-12800, 12800), "sample_b": (-12800, 12800), "tol_de_x100": (0, 10000)}
        v = {}
        for k, (lo, hi) in bounds.items():
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_value")
            v[k] = x
        dL = v["sample_l"] - v["std_l"]
        da = v["sample_a"] - v["std_a"]
        db = v["sample_b"] - v["std_b"]
        n76 = dL * dL + da * da + db * db
        de76 = (math.isqrt(4 * n76) + 1) // 2
        C1 = math.isqrt(v["std_a"] * v["std_a"] + v["std_b"] * v["std_b"])
        C2 = math.isqrt(v["sample_a"] * v["sample_a"] + v["sample_b"] * v["sample_b"])
        dC = C2 - C1
        dhsq = da * da + db * db - dC * dC
        dH = math.isqrt(dhsq if dhsq > 0 else 0)
        Cbar = (C1 + C2) // 2
        Sl = 100 + u.div_he(45 * Cbar, 1000)
        Sh = 100 + u.div_he(15 * Cbar, 1000)
        tL = u.div_he(dL * 100, Sl)
        tC = u.div_he(dC * 100, Sl)
        tH = u.div_he(dH * 100, Sh)
        de2000 = math.isqrt(tL * tL + tC * tC + tH * tH)
        within = de2000 <= v["tol_de_x100"]
        return {"task_id": tid, "status": "valid", "delta_e76_x100": de76, "delta_e2000_x100": de2000, "within_tolerance": within}

    def fn_render_air(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"line_psi", "compressor_kw_per_100cfm", "cost_cents_per_kwh", "hours_per_year", "leaks", "leaks_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("line_psi", "compressor_kw_per_100cfm", "cost_cents_per_kwh", "hours_per_year", "leaks")
        missing = [k for k in req if k not in d or d[k] is None]
        if "leaks" in missing and d.get("leaks_csv") is not None:
            missing.remove("leaks")
        if missing:
            return u.need(tid, missing)
        v = {}
        for k, lo, hi in (("line_psi", 10, 5000), ("compressor_kw_per_100cfm", 1, 1000), ("cost_cents_per_kwh", 1, 100000), ("hours_per_year", 1, 8784)):
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_value")
            v[k] = x
        leaks = []
        if d.get("leaks") is not None:
            src = d["leaks"]
            if not isinstance(src, list):
                return u.inv(tid, "invalid_value")
            for item in src:
                if not isinstance(item, dict) or set(item.keys()) != {"orifice_mils", "count"}:
                    return u.inv(tid, "invalid_value")
                om = u.int_in(item.get("orifice_mils"), 1, 5000)
                ct = u.int_in(item.get("count"), 1, 10000)
                if om is None or ct is None:
                    return u.inv(tid, "invalid_value")
                leaks.append((om, ct))
        elif d.get("leaks_csv") is not None:
            raw = d["leaks_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_value")
            rows = u.parse_csv(raw, ("orifice_mils", "count"), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_value")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2 or not isinstance(row[0], str) or not isinstance(row[1], str):
                    return u.inv(tid, "invalid_value")
                om = u.csv_int(row[0], 1, 5000)
                ct = u.csv_int(row[1], 1, 10000)
                if om is None or ct is None:
                    return u.inv(tid, "invalid_value")
                leaks.append((om, ct))
        else:
            return u.need(tid, ["leaks"])
        if not leaks:
            return u.inv(tid, "invalid_value")
        total_q = 0
        for om, ct in leaks:
            total_q += u.div_he(680 * om * om * v["line_psi"], 1000000) * ct
        kwh = u.div_he(total_q * v["compressor_kw_per_100cfm"] * v["hours_per_year"], 100)
        cost = u.div_he(kwh * v["cost_cents_per_kwh"], 10)
        return {"task_id": tid, "status": "valid", "wasted_scfm_x1000": total_q, "annual_kwh_x1000": kwh, "annual_cost_cents_x100": cost}

    def fn_render_coat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"coating_type", "thickness_mils_x10", "coated_zones"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("coating_type", "thickness_mils_x10", "coated_zones")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        ct = d["coating_type"]
        if not isinstance(ct, str) or ct not in ("acrylic", "silicone", "urethane"):
            return u.inv(tid, "invalid_value")
        th = u.int_in(d["thickness_mils_x10"], 0, 10000)
        if th is None:
            return u.inv(tid, "invalid_value")
        zones = d["coated_zones"]
        if not isinstance(zones, list):
            return u.inv(tid, "invalid_value")
        ok_zones = {"connector", "switch", "test_pad"}
        for z in zones:
            if not isinstance(z, str) or z not in ok_zones:
                return u.inv(tid, "invalid_value")
        zs = set(zones)
        if ct == "acrylic":
            lo, hi = 10, 30
        elif ct == "silicone":
            lo, hi = 20, 50
        else:
            lo, hi = 10, 35
        thick_ok = lo <= th <= hi
        con = "connector" in zs
        sw = "switch" in zs
        tp = "test_pad" in zs
        nviol = int(con) + int(sw) + int(tp)
        return {"task_id": tid, "status": "valid", "thickness_ok": thick_ok, "connector_coated": con, "switch_coated": sw, "test_pad_coated": tp, "keepout_violations": nviol, "ok": thick_ok and nviol == 0}

    def fn_render_pfmea(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"chars", "chars_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        if d.get("chars") is None and d.get("chars_csv") is None:
            missing.append("chars")
        if missing:
            return u.need(tid, missing)
        recs = []
        keys = {"id", "sev", "tol_p", "tol_c", "freq_p", "freq_c", "react_p", "react_c"}
        if d.get("chars") is not None:
            src = d["chars"]
            if not isinstance(src, list):
                return u.inv(tid, "invalid_value")
            for item in src:
                if not isinstance(item, dict) or set(item.keys()) != keys:
                    return u.inv(tid, "invalid_value")
                cid = u.str_id(item.get("id"), 40)
                sev = item.get("sev")
                if cid is None or not isinstance(sev, str) or sev not in ("H", "M", "L"):
                    return u.inv(tid, "invalid_value")
                nums = []
                for k, lo, hi in (("tol_p", 0, 1000000), ("tol_c", 0, 1000000), ("freq_p", 0, 1000000), ("freq_c", 0, 1000000), ("react_p", 0, 1000000), ("react_c", 0, 1000000)):
                    x = u.int_in(item.get(k), lo, hi)
                    if x is None:
                        return u.inv(tid, "invalid_value")
                    nums.append(x)
                recs.append((cid, sev, nums))
        else:
            raw = d["chars_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_value")
            rows = u.parse_csv(raw, ("id", "sev", "tol_p", "tol_c", "freq_p", "freq_c", "react_p", "react_c"), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_value")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 8 or not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "invalid_value")
                cid = u.str_id(row[0], 40)
                sev = row[1]
                if cid is None or sev not in ("H", "M", "L"):
                    return u.inv(tid, "invalid_value")
                nums = []
                for cell, lo, hi in zip(row[2:], (0, 0, 0, 0, 0, 0), (1000000,) * 6):
                    x = u.csv_int(cell, lo, hi)
                    if x is None:
                        return u.inv(tid, "invalid_value")
                    nums.append(x)
                recs.append((cid, sev, nums))
        if not recs:
            return u.inv(tid, "invalid_value")
        seen = set()
        for r in recs:
            if r[0] in seen:
                return u.inv(tid, "invalid_value")
            seen.add(r[0])
        special = tm = fm = rm = 0
        for cid, sev, nums in recs:
            if sev in ("H", "M"):
                special += 1
                if nums[0] != nums[1]:
                    tm += 1
                if nums[2] != nums[3]:
                    fm += 1
                if nums[4] != nums[5]:
                    rm += 1
        return {"task_id": tid, "status": "valid", "special_count": special, "tolerance_mismatches": tm, "frequency_mismatches": fm, "reaction_mismatches": rm, "ok": tm == 0 and fm == 0 and rm == 0}

    RENDER_FNS = {
        "mfg-coil-spring-wahl-stress": fn_render_coil,
        "mfg-colorimetry-delta-e-2000": fn_render_lab,
        "mfg-compressed-air-leak-loss": fn_render_air,
        "mfg-conformal-coat-keepout-qa": fn_render_coat,
        "mfg-control-plan-pfmea-tieout": fn_render_pfmea,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_conveyor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("belt_speed_fpm", "part_pitch_in", "part_mass_lb",
               "incline_pct", "friction_permille", "drive_efficiency_pct")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        speed = u.int_in(d["belt_speed_fpm"], 1, 1000000)
        pitch = u.int_in(d["part_pitch_in"], 1, 1000000)
        mass = u.int_in(d["part_mass_lb"], 1, 1000000000)
        incline = u.int_in(d["incline_pct"], 0, 100)
        friction = u.int_in(d["friction_permille"], 0, 1000)
        eff = u.int_in(d["drive_efficiency_pct"], 1, 100)
        if None in (speed, pitch, mass, incline, friction, eff):
            return u.inv(tid, "bad_input")
        units = u.div_he(speed * 720, pitch)
        fric = u.div_he(mass * friction, 1000)
        lift = u.div_he(mass * incline, 100)
        tension = fric + lift
        hp = u.div_he(tension * speed * 100, 33000 * eff)
        return {
            "task_id": tid, "status": "valid",
            "units_per_hr": units, "friction_lbf": fric,
            "lift_lbf": lift, "tension_lbf": tension, "motor_hp": hp,
        }

    def fn_render_coprod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("batch_cost_cents", "method", "p1_weight_lb", "p1_nrv_cents",
               "p2_weight_lb", "p2_nrv_cents")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        cost = u.int_in(d["batch_cost_cents"], 0, 1000000000000000)
        method = d["method"]
        if not isinstance(method, str) or method not in ("weight", "nrv"):
            return u.inv(tid, "bad_input")
        w1 = u.int_in(d["p1_weight_lb"], 1, 1000000000000)
        n1 = u.int_in(d["p1_nrv_cents"], 0, 1000000000000000)
        w2 = u.int_in(d["p2_weight_lb"], 1, 1000000000000)
        n2 = u.int_in(d["p2_nrv_cents"], 0, 1000000000000000)
        if None in (cost, w1, n1, w2, n2):
            return u.inv(tid, "bad_input")
        if method == "weight":
            b1, b2 = w1, w2
        else:
            b1, b2 = n1, n2
        total = b1 + b2
        if total <= 0:
            return u.inv(tid, "bad_input")
        v1 = cost * b1
        v2 = cost * b2
        c1 = v1 // total
        c2 = v2 // total
        rem = cost - c1 - c2
        if rem == 1:
            if v1 % total >= v2 % total:
                c1 += 1
            else:
                c2 += 1
        return {
            "task_id": tid, "status": "valid", "method": method,
            "p1_cost_cents": c1, "p2_cost_cents": c2,
            "allocated_total_cents": c1 + c2,
        }

    def fn_render_as6081(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("date_code_a", "date_code_b", "acetone_wipe",
               "xray_bondwire", "solderability")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        da = u.parse_date(d["date_code_a"])
        db = u.parse_date(d["date_code_b"])
        if da is None or db is None:
            return u.inv(tid, "bad_input")
        checks = []
        for f in ("acetone_wipe", "xray_bondwire", "solderability"):
            v = u.str_id(d[f], 16)
            if v != "pass" and v != "fail":
                return u.inv(tid, "bad_input")
            checks.append(v)
        pg = d.get("prior_gate")
        if pg is not None:
            pv = u.str_id(pg, 16)
            if pv != "hold" and pv != "release":
                return u.inv(tid, "bad_input")
        same = da == db
        score = (0 if same else 1) + sum(1 for x in checks if x == "fail")
        return {
            "task_id": tid, "status": "valid",
            "date_code_consistent": same, "risk_score": score,
            "decision": "release" if score == 0 else "hold",
        }

    def fn_render_coupon(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("lsl", "confidence_pct"):
            if f not in d or d[f] is None:
                missing.append(f)
        has_json = "readings" in d and d["readings"] is not None
        has_csv = "readings_csv" in d and d["readings_csv"] is not None
        if not has_json and not has_csv:
            missing.append("readings")
        if missing:
            return u.need(tid, missing)
        lsl = u.int_in(d["lsl"], -1000000000, 1000000000)
        conf = u.int_in(d["confidence_pct"], 95, 99)
        if lsl is None or conf is None or (conf != 95 and conf != 99):
            return u.inv(tid, "bad_input")
        vals = []
        if has_json:
            raw = d["readings"]
            if not isinstance(raw, list) or len(raw) < 2 or len(raw) > 10:
                return u.inv(tid, "bad_input")
            for x in raw:
                iv = u.int_in(x, -1000000000, 1000000000)
                if iv is None:
                    return u.inv(tid, "bad_input")
                vals.append(iv)
        else:
            csv_raw = d["readings_csv"]
            if not isinstance(csv_raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(csv_raw, ("reading", "included"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                iv = u.csv_int(row[0], -1000000000, 1000000000)
                bv = u.csv_bool(row[1])
                if iv is None or bv is None:
                    return u.inv(tid, "bad_input")
                if bv:
                    vals.append(iv)
            if len(vals) < 2 or len(vals) > 10:
                return u.inv(tid, "bad_input")
        n = len(vals)
        k95 = (0, 0, 7655000, 4156000, 3178000, 2742000,
               2494000, 2333000, 2219000, 2133000, 2065000)
        k99 = (0, 0, 37100000, 10550000, 6610000, 5040000,
               4200000, 3670000, 3300000, 3030000, 2830000)
        k = k95[n] if conf == 95 else k99[n]
        s = 0
        ss = 0
        for x in vals:
            s += x
            ss += x * x
        mean_micro = u.div_he(s * 1000000, n)
        num = n * ss - s * s
        if num < 0:
            num = 0
        s_micro = math.isqrt((num * 1000000000000) // (n * (n - 1)))
        lower_micro = mean_micro - u.div_he(k * s_micro, 1000000)
        return {
            "task_id": tid, "status": "valid", "n": n,
            "mean": u.div_he(mean_micro, 1000000), "std_micro": s_micro,
            "k_micro": k, "lower_micro": lower_micro,
            "lower_bound": u.div_he(lower_micro, 1000000),
            "meets_lsl": lower_micro >= lsl * 1000000,
        }

    def fn_render_diecast(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("projected_area_in2", "cavity_pressure_psi", "clamp_tons",
               "shot_volume_cm3", "sleeve_dia_mm", "sleeve_len_mm", "biscuit_mm")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        area = u.int_in(d["projected_area_in2"], 1, 1000000)
        press = u.int_in(d["cavity_pressure_psi"], 1, 1000000)
        tons = u.int_in(d["clamp_tons"], 1, 100000)
        shot = u.int_in(d["shot_volume_cm3"], 1, 10000000)
        dia = u.int_in(d["sleeve_dia_mm"], 1, 10000)
        length = u.int_in(d["sleeve_len_mm"], 1, 100000)
        biscuit = u.int_in(d["biscuit_mm"], 1, 10000)
        if None in (area, press, tons, shot, dia, length, biscuit):
            return u.inv(tid, "bad_input")
        force = area * press
        limit = u.div_he(tons * 2000 * 85, 100)
        clamp_ok = force <= limit
        fill_bp = u.div_he(shot * 1000 * 4 * 113 * 10000, 355 * dia * dia * length)
        fill_ok = 4000 <= fill_bp <= 7500
        bmin = (dia * 15) // 100
        bmax = (dia * 35) // 100
        biscuit_ok = bmin <= biscuit <= bmax
        return {
            "task_id": tid, "status": "valid",
            "separating_force_lbf": force, "clamp_limit_lbf": limit,
            "clamp_ok": clamp_ok, "fill_bp": fill_bp, "fill_ok": fill_ok,
            "biscuit_min_mm": bmin, "biscuit_max_mm": bmax,
            "biscuit_ok": biscuit_ok,
            "qa_pass": clamp_ok and fill_ok and biscuit_ok,
        }

    RENDER_FNS = {
        "mfg-conveyor-throughput-torque": fn_render_conveyor,
        "mfg-coproduct-yield-cost-split": fn_render_coprod,
        "mfg-counterfeit-as6081-screen": fn_render_as6081,
        "mfg-coupon-ksigma-tolerance-qa": fn_render_coupon,
        "mfg-diecast-clamp-tonnage-qa": fn_render_diecast,
    }
    return RENDER_FNS


def _init_b2():
    def render_ipc2152(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("trace_width_mil", "copper_oz", "delta_t_c", "trace_length_mm", "current_ma")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        w = u.int_in(d.get("trace_width_mil"), 1, 1000)
        oz = u.int_in(d.get("copper_oz"), 1, 20)
        dt = u.int_in(d.get("delta_t_c"), 0, 150)
        length = u.int_in(d.get("trace_length_mm"), 1, 10000)
        cur = u.int_in(d.get("current_ma"), 0, 100000)
        if w is None or oz is None or dt is None or length is None or cur is None:
            return u.inv(tid, "invalid_input")
        area = u.div_he(w * oz * 137, 100)
        ext = area * (80 + 3 * dt)
        internal = area * (50 + 2 * dt)
        r = u.div_he(2604 * length, 100 * area)
        vdrop = u.div_he(cur * r, 1000)
        return {"task_id": tid, "status": "valid", "area_mils2": area,
                "external_limit_ma": ext, "internal_limit_ma": internal,
                "resistance_mohm": r, "voltage_drop_mv": vdrop,
                "within_external": cur <= ext}

    def render_ipc2221(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "table" not in d:
            return u.need(tid, ["table"])
        table = u.str_id(d.get("table"))
        if table not in ("B1", "B2", "A5", "A6"):
            return u.inv(tid, "invalid_input")
        if "pairs" not in d and "pairs_csv" not in d:
            return u.need(tid, ["pairs", "pairs_csv"])
        vals = []
        if "pairs" in d:
            raw = d.get("pairs")
            if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "invalid_input")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                na = u.str_id(item.get("net_a")); nb = u.str_id(item.get("net_b"))
                pv = u.int_in(item.get("peak_v"), 0, 1000)
                cl = u.int_in(item.get("clearance_mil"), 0, 10000)
                co = item.get("coated")
                if na is None or nb is None or pv is None or cl is None or not isinstance(co, bool):
                    return u.inv(tid, "invalid_input")
                vals.append((pv, cl, co))
        else:
            raw = d.get("pairs_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("net_a", "net_b", "peak_v", "clearance_mil", "coated"), max_rows=50)
            if rows is None or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "invalid_input")
                na = u.str_id(row[0]); nb = u.str_id(row[1])
                pv = u.csv_int(row[2], 0, 1000); cl = u.csv_int(row[3], 0, 10000)
                co = u.csv_bool(row[4])
                if na is None or nb is None or pv is None or cl is None or co is None:
                    return u.inv(tid, "invalid_input")
                vals.append((pv, cl, co))
        vs = (0, 15, 30, 50, 100, 150, 170, 250, 300, 500, 1000)
        tables = {
            "B1": (6, 6, 10, 15, 20, 25, 30, 40, 60, 100, 200),
            "B2": (4, 4, 8, 12, 16, 20, 24, 32, 48, 80, 160),
            "A5": (8, 8, 12, 18, 24, 30, 36, 48, 72, 120, 240),
            "A6": (5, 5, 9, 13, 18, 22, 27, 36, 54, 90, 180),
        }
        arr = tables[table]
        need_coated = table in ("B2", "A6")
        violations = 0; max_req = 0; min_margin = None
        for pv, cl, co in vals:
            if co != need_coated:
                return u.inv(tid, "invalid_input")
            req = arr[-1]
            for i in range(len(vs) - 1):
                if pv <= vs[i + 1]:
                    req = arr[i] + u.div_he((arr[i + 1] - arr[i]) * (pv - vs[i]), vs[i + 1] - vs[i])
                    break
            margin = cl - req
            if margin < 0:
                violations += 1
            if req > max_req:
                max_req = req
            if min_margin is None or margin < min_margin:
                min_margin = margin
        return {"task_id": tid, "status": "valid", "table": table, "pairs": len(vals),
                "violations": violations, "max_required_mil": max_req,
                "min_margin_mil": min_margin, "pass": violations == 0}

    def render_ipc600(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("ipc_class", "padstacks") if k not in d]
        if missing:
            return u.need(tid, missing)
        cls = u.int_in(d.get("ipc_class"), 2, 3)
        stacks = d.get("padstacks")
        if cls is None or not isinstance(stacks, list) or len(stacks) < 1 or len(stacks) > 50:
            return u.inv(tid, "invalid_input")
        req = 2 if cls == 2 else 5
        results = []; overall_min = None; all_pass = True
        for item in stacks:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            name = u.str_id(item.get("name"))
            pad = u.int_in(item.get("pad_mil"), 1, 10000)
            hole = u.int_in(item.get("finished_hole_mil"), 0, 10000)
            fab = u.int_in(item.get("fab_allowance_mil"), 0, 1000)
            if name is None or pad is None or hole is None or fab is None:
                return u.inv(tid, "invalid_input")
            ring = u.div_he(pad - hole - fab, 2)
            passed = ring >= req
            results.append({"name": name, "min_ring_mil": ring, "pass": passed})
            if overall_min is None or ring < overall_min:
                overall_min = ring
            if not passed:
                all_pass = False
        return {"task_id": tid, "status": "valid", "ipc_class": cls,
                "required_ring_mil": req, "min_ring_mil": overall_min,
                "all_pass": all_pass, "results": results}

    def render_iso14644(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "iso_class" not in d:
            return u.need(tid, ["iso_class"])
        cls = u.int_in(d.get("iso_class"), 5, 8)
        if cls is None:
            return u.inv(tid, "invalid_input")
        if "samples" not in d and "samples_csv" not in d:
            return u.need(tid, ["samples", "samples_csv"])
        vals = []
        if "samples" in d:
            raw = d.get("samples")
            if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "invalid_input")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                loc = u.str_id(item.get("location"))
                c05 = u.int_in(item.get("count_05"), 0, 10000000)
                c50 = u.int_in(item.get("count_50"), 0, 10000000)
                if loc is None or c05 is None or c50 is None:
                    return u.inv(tid, "invalid_input")
                vals.append((c05, c50))
        else:
            raw = d.get("samples_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("location", "count_05", "count_50"), max_rows=50)
            if rows is None or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "invalid_input")
                loc = u.str_id(row[0])
                c05 = u.csv_int(row[1], 0, 10000000)
                c50 = u.csv_int(row[2], 0, 10000000)
                if loc is None or c05 is None or c50 is None:
                    return u.inv(tid, "invalid_input")
                vals.append((c05, c50))
        import math
        n = len(vals)
        a = [v[0] for v in vals]; b = [v[1] for v in vals]
        sa = sum(a); sb = sum(b)
        qa = sum(x * x for x in a); qb = sum(x * x for x in b)
        ma = u.div_he(sa, n); mb = u.div_he(sb, n)
        if n < 10 and n > 1:
            na = n * qa - sa * sa; nb = n * qb - sb * sb
            if na < 0:
                na = 0
            if nb < 0:
                nb = 0
            rd = math.isqrt(n - 1)
            if rd < 1:
                rd = 1
            ua = ma + u.div_he(196 * math.isqrt(na), 100 * n * rd)
            ub = mb + u.div_he(196 * math.isqrt(nb), 100 * n * rd)
        else:
            ua = ma; ub = mb
        limits = {5: (3520, 29), 6: (35200, 293), 7: (352000, 2930), 8: (3520000, 29300)}
        la, lb = limits[cls]
        ea = ua if n < 10 else ma
        eb = ub if n < 10 else mb
        return {"task_id": tid, "status": "valid", "iso_class": cls, "locations": n,
                "mean_05": ma, "mean_50": mb, "ucl_05": ua, "ucl_50": ub,
                "pass": ea <= la and eb <= lb}

    def render_iso286(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("nominal_mm", "fit") if k not in d]
        if missing:
            return u.need(tid, missing)
        nominal = u.int_in(d.get("nominal_mm"), 1, 315)
        fit = u.str_id(d.get("fit"))
        if nominal is None or fit is None or fit not in ("H7/g6", "H7/p6"):
            return u.inv(tid, "invalid_input")
        table = (
            (0, 3, 4, 6, 10, -2, 6),
            (3, 6, 5, 8, 12, -4, 12),
            (6, 10, 6, 9, 15, -5, 15),
            (10, 18, 8, 11, 18, -6, 18),
            (18, 30, 9, 13, 21, -7, 22),
            (30, 50, 11, 16, 25, -9, 26),
            (50, 80, 13, 19, 30, -10, 32),
            (80, 120, 15, 22, 35, -12, 37),
            (120, 180, 18, 25, 40, -14, 43),
            (180, 250, 20, 29, 46, -15, 50),
            (250, 315, 23, 32, 52, -17, 56),
        )
        row = None
        for r in table:
            if r[0] < nominal <= r[1]:
                row = r
                break
        if row is None:
            return u.inv(tid, "invalid_input")
        it6 = row[3]; it7 = row[4]; g_es = row[5]; p_ei = row[6]
        hole_min = 0; hole_max = it7
        if fit == "H7/g6":
            shaft_max = g_es
            shaft_min = g_es - it6
        else:
            shaft_min = p_ei
            shaft_max = p_ei + it6
        return {"task_id": tid, "status": "valid", "nominal_mm": nominal, "fit": fit,
                "hole_min_um": hole_min, "hole_max_um": hole_max,
                "shaft_min_um": shaft_min, "shaft_max_um": shaft_max,
                "min_clearance_um": hole_min - shaft_max,
                "max_clearance_um": hole_max - shaft_min}

    RENDER_FNS = {
        "mfg-ipc2152-trace-ampacity": render_ipc2152,
        "mfg-ipc2221-creepage-clearance": render_ipc2221,
        "mfg-ipc600-annular-ring-check": render_ipc600,
        "mfg-iso14644-cleanroom-class": render_iso14644,
        "mfg-iso286-hole-shaft-fit-calc": render_iso286,
    }
    return RENDER_FNS


def _init_b3():
    def fn_step(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("length_unit", "entity_count", "assembly_nodes", "leaf_parts", "bom_leaves", "bbox_x", "bbox_y", "bbox_z")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        lu = d["length_unit"]
        if not isinstance(lu, str) or lu not in ("mm", "inch"):
            return u.inv(tid, "bad_length_unit")
        ec = u.int_in(d["entity_count"], 1, 10000000)
        if ec is None:
            return u.inv(tid, "bad_entity_count")
        an = u.int_in(d["assembly_nodes"], 1, 1000000)
        if an is None:
            return u.inv(tid, "bad_assembly_nodes")
        lp = u.int_in(d["leaf_parts"], 1, 1000000)
        if lp is None:
            return u.inv(tid, "bad_leaf_parts")
        bl = u.int_in(d["bom_leaves"], 1, 1000000)
        if bl is None:
            return u.inv(tid, "bad_bom_leaves")
        bx = u.int_in(d["bbox_x"], 1, 100000000)
        if bx is None:
            return u.inv(tid, "bad_bbox_x")
        by = u.int_in(d["bbox_y"], 1, 100000000)
        if by is None:
            return u.inv(tid, "bad_bbox_y")
        bz = u.int_in(d["bbox_z"], 1, 100000000)
        if bz is None:
            return u.inv(tid, "bad_bbox_z")
        if an + lp > ec:
            return u.inv(tid, "entity_index_short")
        if lp != bl:
            return u.inv(tid, "bom_leaf_mismatch")
        fac = 1000 if lu == "mm" else 25400
        return {
            "task_id": tid,
            "status": "valid",
            "length_unit": lu,
            "unit_um": fac,
            "bbox_mm_x": u.div_he(bx * fac, 1000),
            "bbox_mm_y": u.div_he(by * fac, 1000),
            "bbox_mm_z": u.div_he(bz * fac, 1000),
            "assembly_nodes": an,
            "leaf_parts": lp,
            "bom_leaves": bl,
            "bom_match": True,
            "entity_count": ec,
        }

    def fn_mesh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("unit", "vertices", "edges", "triangles", "boundary_edges", "nonmanifold_edges", "signed_volume_um3", "bbox_x", "bbox_y", "bbox_z")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        unit = d["unit"]
        if not isinstance(unit, str) or unit not in ("mm", "inch"):
            return u.inv(tid, "bad_unit")
        v = u.int_in(d["vertices"], 3, 100000000)
        if v is None:
            return u.inv(tid, "bad_vertices")
        e = u.int_in(d["edges"], 3, 100000000)
        if e is None:
            return u.inv(tid, "bad_edges")
        f = u.int_in(d["triangles"], 1, 100000000)
        if f is None:
            return u.inv(tid, "bad_triangles")
        bd = u.int_in(d["boundary_edges"], 0, 100000000)
        if bd is None:
            return u.inv(tid, "bad_boundary_edges")
        nm = u.int_in(d["nonmanifold_edges"], 0, 100000000)
        if nm is None:
            return u.inv(tid, "bad_nonmanifold_edges")
        vol = u.int_in(d["signed_volume_um3"], -1000000000000000000, 1000000000000000000)
        if vol is None:
            return u.inv(tid, "bad_signed_volume_um3")
        bx = u.int_in(d["bbox_x"], 1, 100000000)
        if bx is None:
            return u.inv(tid, "bad_bbox_x")
        by = u.int_in(d["bbox_y"], 1, 100000000)
        if by is None:
            return u.inv(tid, "bad_bbox_y")
        bz = u.int_in(d["bbox_z"], 1, 100000000)
        if bz is None:
            return u.inv(tid, "bad_bbox_z")
        if bd != 0 or nm != 0 or e * 2 != f * 3:
            return u.inv(tid, "not_watertight_2manifold")
        chi = v - e + f
        if chi != 2:
            return u.inv(tid, "bad_euler_characteristic")
        if vol <= 0:
            return u.inv(tid, "nonpositive_signed_volume")
        fac = 1000 if unit == "mm" else 25400
        mx = max(bx, by, bz)
        mxmm = u.div_he(mx * fac, 1000)
        if mxmm > 5000:
            return u.inv(tid, "bbox_out_of_bounds")
        return {
            "task_id": tid,
            "status": "valid",
            "unit": unit,
            "unit_um": fac,
            "vertices": v,
            "edges": e,
            "triangles": f,
            "boundary_edges": bd,
            "nonmanifold_edges": nm,
            "euler_characteristic": chi,
            "signed_volume_um3": vol,
            "bbox_mm_x": u.div_he(bx * fac, 1000),
            "bbox_mm_y": u.div_he(by * fac, 1000),
            "bbox_mm_z": u.div_he(bz * fac, 1000),
            "max_dim_mm": mxmm,
            "manifold": True,
            "volume_positive": True,
        }

    def fn_rough(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ra_pm", "process")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ra = u.int_in(d["ra_pm"], 1000, 50000000)
        if ra is None:
            return u.inv(tid, "bad_ra_pm")
        pr = d["process"]
        caps = {"polished": 25000, "honed": 100000, "ground": 400000, "turned": 1600000, "milled": 3200000}
        if not isinstance(pr, str) or pr not in caps:
            return u.inv(tid, "unknown_process")
        grade = 12
        ths = ((25000, 1), (50000, 2), (100000, 3), (200000, 4), (400000, 5), (800000, 6), (1600000, 7), (3200000, 8), (6300000, 9), (12500000, 10), (25000000, 11), (50000000, 12))
        for lim, g in ths:
            if ra <= lim:
                grade = g
                break
        cap = caps[pr]
        capable = ra >= cap
        return {
            "task_id": tid,
            "status": "valid",
            "ra_um_milli": u.div_he(ra, 1000),
            "ra_uin_milli": u.div_he(ra * 1000, 25400),
            "n_grade": grade,
            "rz_um_milli": u.div_he(ra * 4, 1000),
            "process": pr,
            "process_min_ra_pm": cap,
            "capable": capable,
            "flagged": not capable,
        }

    def fn_takt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("demand_units", "available_s", "elems")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        du = u.int_in(d["demand_units"], 1, 1000000)
        if du is None:
            return u.inv(tid, "bad_demand_units")
        av = u.int_in(d["available_s"], 1, 1000000000)
        if av is None:
            return u.inv(tid, "bad_available_s")
        takt = u.div_he(av, du)
        if takt < 1:
            return u.inv(tid, "takt_below_one")
        elems = d["elems"]
        if not isinstance(elems, list) or len(elems) < 1 or len(elems) > 50:
            return u.inv(tid, "bad_elems")
        idmap = {}
        for item in elems:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_element")
            iid = u.int_in(item.get("id"), 1, 1000000)
            if iid is None:
                return u.inv(tid, "bad_element")
            t = u.int_in(item.get("t"), 1, 10000000)
            if t is None:
                return u.inv(tid, "bad_element")
            p = u.int_in(item.get("p"), 0, 1000000)
            if p is None:
                return u.inv(tid, "bad_element")
            s = u.int_in(item.get("s"), 1, 1000)
            if s is None:
                return u.inv(tid, "bad_element")
            if iid in idmap:
                return u.inv(tid, "duplicate_element_id")
            idmap[iid] = (t, p, s)
        order = sorted(idmap)
        for iid in order:
            p = idmap[iid][1]
            if p != 0 and p not in idmap:
                return u.inv(tid, "unknown_predecessor")
        for start in order:
            cur = start
            seen = set()
            while cur != 0:
                if cur in seen:
                    return u.inv(tid, "precedence_cycle")
                seen.add(cur)
                cur = idmap[cur][1]
        for iid in order:
            p = idmap[iid][1]
            s = idmap[iid][2]
            if p != 0 and idmap[p][2] > s:
                return u.inv(tid, "precedence_station_order")
        stime = {}
        for iid in order:
            t = idmap[iid][0]
            s = idmap[iid][2]
            stime[s] = stime.get(s, 0) + t
        stations = sorted(stime)
        if stations != list(range(1, len(stations) + 1)):
            return u.inv(tid, "station_ids_not_contiguous")
        max_cycle = max(stime.values())
        total = sum(idmap[i][0] for i in idmap)
        eff = u.div_he(total * 100, len(stations) * max_cycle)
        return {
            "task_id": tid,
            "status": "valid",
            "demand_units": du,
            "available_s": av,
            "takt_s": takt,
            "stations_used": len(stations),
            "cycle_times": [stime[k] for k in stations],
            "max_cycle_s": max_cycle,
            "all_cycle_le_takt": max_cycle <= takt,
            "total_work_s": total,
            "efficiency_pct": eff,
        }

    def fn_thermo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("surface_mm2", "footprint_mm2", "gauge_um", "spec_um", "corner_pct")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sf = u.int_in(d["surface_mm2"], 1, 1000000000)
        if sf is None:
            return u.inv(tid, "bad_surface_mm2")
        fp = u.int_in(d["footprint_mm2"], 1, 1000000000)
        if fp is None:
            return u.inv(tid, "bad_footprint_mm2")
        gg = u.int_in(d["gauge_um"], 1, 1000000)
        if gg is None:
            return u.inv(tid, "bad_gauge_um")
        sp = u.int_in(d["spec_um"], 1, 100000)
        if sp is None:
            return u.inv(tid, "bad_spec_um")
        cp = u.int_in(d["corner_pct"], 1, 100)
        if cp is None:
            return u.inv(tid, "bad_corner_pct")
        if sf < fp:
            return u.inv(tid, "surface_lt_footprint")
        ratio = u.div_he(sf * 1000, fp)
        avg = u.div_he(gg * fp, sf)
        mn = u.div_he(gg * fp * cp, sf * 100)
        return {
            "task_id": tid,
            "status": "valid",
            "surface_mm2": sf,
            "footprint_mm2": fp,
            "areal_draw_ratio_milli": ratio,
            "starting_gauge_um": gg,
            "corner_pct": cp,
            "avg_wall_um": avg,
            "min_corner_wall_um": mn,
            "spec_um": sp,
            "spec_met": mn >= sp,
            "margin_um": mn - sp,
        }

    RENDER_FNS = {
        "mfg-step-ap214-tree-unit-qa": fn_step,
        "mfg-stl-3mf-manifold-check": fn_mesh,
        "mfg-surface-roughness-ra-rz": fn_rough,
        "mfg-takt-line-balance-yamazumi": fn_takt,
        "mfg-thermoform-draw-ratio-calc": fn_thermo,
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
