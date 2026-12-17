#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-coil-spring-wahl-stress."""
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

    def fn_check_coil(tid, d, u):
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
        vals = {}
        for k, lo, hi in (("wire_dia_um", 10, 50000), ("mean_dia_um", 100, 1000000), ("active_coils", 1, 1000), ("load_n", 1, 1000000), ("g_mpa", 1000, 200000), ("compressed_height_um", 100, 10000000), ("allowable_mpa", 1, 5000)):
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_value")
            vals[k] = x
        w, D, Na, F, G = vals["wire_dia_um"], vals["mean_dia_um"], vals["active_coils"], vals["load_n"], vals["g_mpa"]
        Hc, allow = vals["compressed_height_um"], vals["allowable_mpa"]
        if D <= w:
            return u.inv(tid, "invalid_value")
        C = u.div_he(100 * D, w)
        num = (4 * D - w) * 1000 * D + 615 * w * (4 * D - 4 * w)
        den = (4 * D - 4 * w) * 1000 * D
        kw = u.div_he(num * 10000, den)
        hs = w * (Na + 2)
        rate = u.div_he(G * (w * w * w * w), 8 * (D * D * D) * Na * 1000)
        stress = u.div_he(kw * 8 * F * D * 113 * 1000000 * 100, 10000 * 355 * (w * w * w))
        return {"task_id": tid, "status": "valid", "spring_index_c_x100": C, "wahl_kw_x10000": kw, "rate_n_per_mm": rate, "solid_height_um": hs, "stress_mpa_x100": stress, "ok": (hs < Hc) and (stress <= allow * 100)}

    def fn_check_lab(tid, d, u):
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
        v = {}
        for k, lo, hi in (("std_l", 0, 10000), ("std_a", -12800, 12800), ("std_b", -12800, 12800), ("sample_l", 0, 10000), ("sample_a", -12800, 12800), ("sample_b", -12800, 12800), ("tol_de_x100", 0, 10000)):
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_value")
            v[k] = x
        dL = v["sample_l"] - v["std_l"]
        da = v["sample_a"] - v["std_a"]
        db = v["sample_b"] - v["std_b"]
        de76 = (math.isqrt(4 * (dL * dL + da * da + db * db)) + 1) // 2
        C1 = math.isqrt(v["std_a"] ** 2 + v["std_b"] ** 2)
        C2 = math.isqrt(v["sample_a"] ** 2 + v["sample_b"] ** 2)
        dC = C2 - C1
        rem = da * da + db * db - dC * dC
        dH = math.isqrt(rem if rem > 0 else 0)
        Cbar = (C1 + C2) // 2
        Sl = 100 + u.div_he(45 * Cbar, 1000)
        Sh = 100 + u.div_he(15 * Cbar, 1000)
        tL = u.div_he(dL * 100, Sl)
        tC = u.div_he(dC * 100, Sl)
        tH = u.div_he(dH * 100, Sh)
        de2000 = math.isqrt(tL ** 2 + tC ** 2 + tH ** 2)
        return {"task_id": tid, "status": "valid", "delta_e76_x100": de76, "delta_e2000_x100": de2000, "within_tolerance": de2000 <= v["tol_de_x100"]}

    def fn_check_air(tid, d, u):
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
        vals = {}
        for k, lo, hi in (("line_psi", 10, 5000), ("compressor_kw_per_100cfm", 1, 1000), ("cost_cents_per_kwh", 1, 100000), ("hours_per_year", 1, 8784)):
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_value")
            vals[k] = x
        leaks = []
        if d.get("leaks") is not None:
            if not isinstance(d["leaks"], list):
                return u.inv(tid, "invalid_value")
            for item in d["leaks"]:
                if not isinstance(item, dict) or set(item.keys()) != {"orifice_mils", "count"}:
                    return u.inv(tid, "invalid_value")
                a = u.int_in(item.get("orifice_mils"), 1, 5000)
                b = u.int_in(item.get("count"), 1, 10000)
                if a is None or b is None:
                    return u.inv(tid, "invalid_value")
                leaks.append((a, b))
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
                a = u.csv_int(row[0], 1, 5000)
                b = u.csv_int(row[1], 1, 10000)
                if a is None or b is None:
                    return u.inv(tid, "invalid_value")
                leaks.append((a, b))
        else:
            return u.need(tid, ["leaks"])
        if len(leaks) == 0:
            return u.inv(tid, "invalid_value")
        qsum = 0
        for om, ct in leaks:
            qsum += u.div_he(680 * (om ** 2) * vals["line_psi"], 1000000) * ct
        kwh = u.div_he(qsum * vals["compressor_kw_per_100cfm"] * vals["hours_per_year"], 100)
        cost = u.div_he(kwh * vals["cost_cents_per_kwh"], 10)
        return {"task_id": tid, "status": "valid", "wasted_scfm_x1000": qsum, "annual_kwh_x1000": kwh, "annual_cost_cents_x100": cost}

    def fn_check_coat(tid, d, u):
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
        if not isinstance(d["coated_zones"], list):
            return u.inv(tid, "invalid_value")
        for z in d["coated_zones"]:
            if not isinstance(z, str) or z not in {"connector", "switch", "test_pad"}:
                return u.inv(tid, "invalid_value")
        zs = set(d["coated_zones"])
        bound = {"acrylic": (10, 30), "silicone": (20, 50), "urethane": (10, 35)}[ct]
        thick_ok = bound[0] <= th <= bound[1]
        con, sw, tp = "connector" in zs, "switch" in zs, "test_pad" in zs
        nviol = int(con) + int(sw) + int(tp)
        return {"task_id": tid, "status": "valid", "thickness_ok": thick_ok, "connector_coated": con, "switch_coated": sw, "test_pad_coated": tp, "keepout_violations": nviol, "ok": thick_ok and nviol == 0}

    def fn_check_pfmea(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"chars", "chars_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        if d.get("chars") is None and d.get("chars_csv") is None:
            return u.need(tid, ["chars"])
        recs = []
        keys = {"id", "sev", "tol_p", "tol_c", "freq_p", "freq_c", "react_p", "react_c"}
        if d.get("chars") is not None:
            if not isinstance(d["chars"], list):
                return u.inv(tid, "invalid_value")
            for item in d["chars"]:
                if not isinstance(item, dict) or set(item.keys()) != keys:
                    return u.inv(tid, "invalid_value")
                cid = u.str_id(item.get("id"), 40)
                sev = item.get("sev")
                if cid is None or not isinstance(sev, str) or sev not in ("H", "M", "L"):
                    return u.inv(tid, "invalid_value")
                vals = []
                for k in ("tol_p", "tol_c", "freq_p", "freq_c", "react_p", "react_c"):
                    x = u.int_in(item.get(k), 0, 1000000)
                    if x is None:
                        return u.inv(tid, "invalid_value")
                    vals.append(x)
                recs.append((cid, sev, vals))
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
                vals = []
                for cell in row[2:]:
                    x = u.csv_int(cell, 0, 1000000)
                    if x is None:
                        return u.inv(tid, "invalid_value")
                    vals.append(x)
                recs.append((cid, sev, vals))
        if len(recs) == 0:
            return u.inv(tid, "invalid_value")
        seen = set()
        for r in recs:
            if r[0] in seen:
                return u.inv(tid, "invalid_value")
            seen.add(r[0])
        tm = fm = rm = special = 0
        for cid, sev, vals in recs:
            if sev == "H" or sev == "M":
                special += 1
                tm += int(vals[0] != vals[1])
                fm += int(vals[2] != vals[3])
                rm += int(vals[4] != vals[5])
        return {"task_id": tid, "status": "valid", "special_count": special, "tolerance_mismatches": tm, "frequency_mismatches": fm, "reaction_mismatches": rm, "ok": tm == 0 and fm == 0 and rm == 0}

    CHECK_FNS = {
        "mfg-coil-spring-wahl-stress": fn_check_coil,
        "mfg-colorimetry-delta-e-2000": fn_check_lab,
        "mfg-compressed-air-leak-loss": fn_check_air,
        "mfg-conformal-coat-keepout-qa": fn_check_coat,
        "mfg-control-plan-pfmea-tieout": fn_check_pfmea,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_conveyor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("belt_speed_fpm", "part_pitch_in", "part_mass_lb",
                 "incline_pct", "friction_permille", "drive_efficiency_pct")
        miss = []
        for name in names:
            if name not in d or d[name] is None:
                miss.append(name)
        if miss:
            return u.need(tid, miss)
        v_speed = u.int_in(d["belt_speed_fpm"], 1, 1000000)
        v_pitch = u.int_in(d["part_pitch_in"], 1, 1000000)
        v_mass = u.int_in(d["part_mass_lb"], 1, 1000000000)
        v_inc = u.int_in(d["incline_pct"], 0, 100)
        v_fric = u.int_in(d["friction_permille"], 0, 1000)
        v_eff = u.int_in(d["drive_efficiency_pct"], 1, 100)
        if v_speed is None or v_pitch is None or v_mass is None or v_inc is None or v_fric is None or v_eff is None:
            return u.inv(tid, "bad_input")
        t_fric = u.div_he(v_mass * v_fric, 1000)
        t_lift = u.div_he(v_mass * v_inc, 100)
        t_sum = t_fric + t_lift
        return {
            "task_id": tid, "status": "valid",
            "units_per_hr": u.div_he(v_speed * 720, v_pitch),
            "friction_lbf": t_fric, "lift_lbf": t_lift,
            "tension_lbf": t_sum,
            "motor_hp": u.div_he(t_sum * v_speed * 100, 33000 * v_eff),
        }

    def fn_check_coprod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("batch_cost_cents", "method", "p1_weight_lb", "p1_nrv_cents",
                "p2_weight_lb", "p2_nrv_cents")
        gaps = []
        for k in keys:
            if k not in d or d[k] is None:
                gaps.append(k)
        if gaps:
            return u.need(tid, gaps)
        batch = u.int_in(d["batch_cost_cents"], 0, 1000000000000000)
        mode = d["method"]
        if not isinstance(mode, str) or mode != "weight" and mode != "nrv":
            return u.inv(tid, "bad_input")
        a_w = u.int_in(d["p1_weight_lb"], 1, 1000000000000)
        a_n = u.int_in(d["p1_nrv_cents"], 0, 1000000000000000)
        b_w = u.int_in(d["p2_weight_lb"], 1, 1000000000000)
        b_n = u.int_in(d["p2_nrv_cents"], 0, 1000000000000000)
        if batch is None or a_w is None or a_n is None or b_w is None or b_n is None:
            return u.inv(tid, "bad_input")
        x = a_n if mode == "nrv" else a_w
        y = b_n if mode == "nrv" else b_w
        denom = x + y
        if denom == 0:
            return u.inv(tid, "bad_input")
        p1 = (batch * x) // denom
        p2 = (batch * y) // denom
        if p1 + p2 < batch:
            left = batch - p1 - p2
            if left == 1:
                if (batch * x) % denom >= (batch * y) % denom:
                    p1 += 1
                else:
                    p2 += 1
            else:
                return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid", "method": mode,
            "p1_cost_cents": p1, "p2_cost_cents": p2,
            "allocated_total_cents": p1 + p2,
        }

    def fn_check_as6081(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("date_code_a", "date_code_b", "acetone_wipe",
               "xray_bondwire", "solderability")
        absent = []
        for f in req:
            if f not in d or d[f] is None:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        date1 = u.parse_date(d["date_code_a"])
        date2 = u.parse_date(d["date_code_b"])
        if date1 is None or date2 is None:
            return u.inv(tid, "bad_input")
        ok_list = []
        for f in ("acetone_wipe", "xray_bondwire", "solderability"):
            sv = u.str_id(d[f], 16)
            if sv != "pass" and sv != "fail":
                return u.inv(tid, "bad_input")
            ok_list.append(sv)
        pg = d.get("prior_gate")
        if pg is not None:
            pv = u.str_id(pg, 16)
            if pv != "hold" and pv != "release":
                return u.inv(tid, "bad_input")
        fails = 0
        for sv in ok_list:
            if sv == "fail":
                fails += 1
        if date1 != date2:
            fails += 1
        return {
            "task_id": tid, "status": "valid",
            "date_code_consistent": date1 == date2, "risk_score": fails,
            "decision": "release" if fails == 0 else "hold",
        }

    def fn_check_coupon(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        gaps = []
        for f in ("lsl", "confidence_pct"):
            if f not in d or d[f] is None:
                gaps.append(f)
        jmode = "readings" in d and d["readings"] is not None
        cmode = "readings_csv" in d and d["readings_csv"] is not None
        if not jmode and not cmode:
            gaps.append("readings")
        if gaps:
            return u.need(tid, gaps)
        low_spec = u.int_in(d["lsl"], -1000000000, 1000000000)
        pct = u.int_in(d["confidence_pct"], 95, 99)
        if low_spec is None or pct is None or pct not in (95, 99):
            return u.inv(tid, "bad_input")
        data = []
        if jmode:
            arr = d["readings"]
            if not isinstance(arr, list) or len(arr) < 2 or len(arr) > 10:
                return u.inv(tid, "bad_input")
            for item in arr:
                numv = u.int_in(item, -1000000000, 1000000000)
                if numv is None:
                    return u.inv(tid, "bad_input")
                data.append(numv)
        else:
            text = d["readings_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(text, ("reading", "included"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for line in parsed:
                if not isinstance(line, list) or len(line) != 2:
                    return u.inv(tid, "bad_input")
                numv = u.csv_int(line[0], -1000000000, 1000000000)
                keep = u.csv_bool(line[1])
                if numv is None or keep is None:
                    return u.inv(tid, "bad_input")
                if keep:
                    data.append(numv)
            if len(data) < 2 or len(data) > 10:
                return u.inv(tid, "bad_input")
        n = len(data)
        table95 = (0, 0, 7655000, 4156000, 3178000, 2742000,
                   2494000, 2333000, 2219000, 2133000, 2065000)
        table99 = (0, 0, 37100000, 10550000, 6610000, 5040000,
                   4200000, 3670000, 3300000, 3030000, 2830000)
        kk = table95[n] if pct == 95 else table99[n]
        total = sum(data)
        sq_total = sum(v * v for v in data)
        mean_micro = u.div_he(total * 1000000, n)
        spread = n * sq_total - total * total
        if spread < 0:
            spread = 0
        std_micro = math.isqrt((spread * 1000000000000) // (n * (n - 1)))
        lb_micro = mean_micro - u.div_he(kk * std_micro, 1000000)
        return {
            "task_id": tid, "status": "valid", "n": n,
            "mean": u.div_he(mean_micro, 1000000), "std_micro": std_micro,
            "k_micro": kk, "lower_micro": lb_micro,
            "lower_bound": u.div_he(lb_micro, 1000000),
            "meets_lsl": lb_micro >= low_spec * 1000000,
        }

    def fn_check_diecast(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("projected_area_in2", "cavity_pressure_psi", "clamp_tons",
                  "shot_volume_cm3", "sleeve_dia_mm", "sleeve_len_mm", "biscuit_mm")
        miss = []
        for f in fields:
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        v_area = u.int_in(d["projected_area_in2"], 1, 1000000)
        v_press = u.int_in(d["cavity_pressure_psi"], 1, 1000000)
        v_tons = u.int_in(d["clamp_tons"], 1, 100000)
        v_shot = u.int_in(d["shot_volume_cm3"], 1, 10000000)
        v_dia = u.int_in(d["sleeve_dia_mm"], 1, 10000)
        v_len = u.int_in(d["sleeve_len_mm"], 1, 100000)
        v_bis = u.int_in(d["biscuit_mm"], 1, 10000)
        if v_area is None or v_press is None or v_tons is None or v_shot is None or v_dia is None or v_len is None or v_bis is None:
            return u.inv(tid, "bad_input")
        sep = v_area * v_press
        cap = u.div_he(v_tons * 2000 * 85, 100)
        fbp = u.div_he(v_shot * 1000 * 4 * 113 * 10000, 355 * v_dia * v_dia * v_len)
        lo = (v_dia * 15) // 100
        hi = (v_dia * 35) // 100
        c_ok = sep <= cap
        f_ok = 4000 <= fbp <= 7500
        b_ok = lo <= v_bis <= hi
        return {
            "task_id": tid, "status": "valid",
            "separating_force_lbf": sep, "clamp_limit_lbf": cap,
            "clamp_ok": c_ok, "fill_bp": fbp, "fill_ok": f_ok,
            "biscuit_min_mm": lo, "biscuit_max_mm": hi,
            "biscuit_ok": b_ok, "qa_pass": c_ok and f_ok and b_ok,
        }

    CHECK_FNS = {
        "mfg-conveyor-throughput-torque": fn_check_conveyor,
        "mfg-coproduct-yield-cost-split": fn_check_coprod,
        "mfg-counterfeit-as6081-screen": fn_check_as6081,
        "mfg-coupon-ksigma-tolerance-qa": fn_check_coupon,
        "mfg-diecast-clamp-tonnage-qa": fn_check_diecast,
    }
    return CHECK_FNS


def _init_b2():
    def check_ipc2152(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = []
        for k in ("trace_width_mil", "copper_oz", "delta_t_c", "trace_length_mm", "current_ma"):
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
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

    def check_ipc2221(tid, d, u):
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
        volts = (0, 15, 30, 50, 100, 150, 170, 250, 300, 500, 1000)
        arr_map = {
            "B1": (6, 6, 10, 15, 20, 25, 30, 40, 60, 100, 200),
            "B2": (4, 4, 8, 12, 16, 20, 24, 32, 48, 80, 160),
            "A5": (8, 8, 12, 18, 24, 30, 36, 48, 72, 120, 240),
            "A6": (5, 5, 9, 13, 18, 22, 27, 36, 54, 90, 180),
        }
        arr = arr_map[table]
        want_coated = table in ("B2", "A6")
        violations = 0; max_req = 0; min_margin = None
        for pv, cl, co in vals:
            if co != want_coated:
                return u.inv(tid, "invalid_input")
            req = arr[-1]
            for i in range(len(volts) - 1):
                if pv <= volts[i + 1]:
                    req = arr[i] + u.div_he((arr[i + 1] - arr[i]) * (pv - volts[i]), volts[i + 1] - volts[i])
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

    def check_ipc600(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = []
        for k in ("ipc_class", "padstacks"):
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        cls = u.int_in(d.get("ipc_class"), 2, 3)
        stacks = d.get("padstacks")
        if cls is None or not isinstance(stacks, list) or len(stacks) < 1 or len(stacks) > 50:
            return u.inv(tid, "invalid_input")
        req = 2 if cls == 2 else 5
        results = []; low = None; ok_all = True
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
            if low is None or ring < low:
                low = ring
            if not passed:
                ok_all = False
        return {"task_id": tid, "status": "valid", "ipc_class": cls,
                "required_ring_mil": req, "min_ring_mil": low,
                "all_pass": ok_all, "results": results}

    def check_iso14644(tid, d, u):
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
        xs = [v[0] for v in vals]; ys = [v[1] for v in vals]
        sx = sum(xs); sy = sum(ys)
        qx = sum(x * x for x in xs); qy = sum(x * x for x in ys)
        mx = u.div_he(sx, n); my = u.div_he(sy, n)
        if n < 10 and n > 1:
            vx = n * qx - sx * sx; vy = n * qy - sy * sy
            if vx < 0:
                vx = 0
            if vy < 0:
                vy = 0
            root = math.isqrt(n - 1)
            if root < 1:
                root = 1
            ux = mx + u.div_he(196 * math.isqrt(vx), 100 * n * root)
            uy = my + u.div_he(196 * math.isqrt(vy), 100 * n * root)
        else:
            ux = mx; uy = my
        limits = {5: (3520, 29), 6: (35200, 293), 7: (352000, 2930), 8: (3520000, 29300)}
        lx, ly = limits[cls]
        ex = ux if n < 10 else mx
        ey = uy if n < 10 else my
        return {"task_id": tid, "status": "valid", "iso_class": cls, "locations": n,
                "mean_05": mx, "mean_50": my, "ucl_05": ux, "ucl_50": uy,
                "pass": ex <= lx and ey <= ly}

    def check_iso286(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = []
        for k in ("nominal_mm", "fit"):
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        nominal = u.int_in(d.get("nominal_mm"), 1, 315)
        fit = u.str_id(d.get("fit"))
        if nominal is None or fit is None or fit not in ("H7/g6", "H7/p6"):
            return u.inv(tid, "invalid_input")
        rows = (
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
        picked = None
        for r in rows:
            if r[0] < nominal <= r[1]:
                picked = r
                break
        if picked is None:
            return u.inv(tid, "invalid_input")
        it6 = picked[3]; it7 = picked[4]; g_es = picked[5]; p_ei = picked[6]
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

    CHECK_FNS = {
        "mfg-ipc2152-trace-ampacity": check_ipc2152,
        "mfg-ipc2221-creepage-clearance": check_ipc2221,
        "mfg-ipc600-annular-ring-check": check_ipc600,
        "mfg-iso14644-cleanroom-class": check_iso14644,
        "mfg-iso286-hole-shaft-fit-calc": check_iso286,
    }
    return CHECK_FNS


def _init_b3():
    def chk_step(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = ("length_unit", "entity_count", "assembly_nodes", "leaf_parts", "bom_leaves", "bbox_x", "bbox_y", "bbox_z")
        gone = [k for k in need if k not in d or d[k] is None]
        if gone:
            return u.need(tid, gone)
        unit = d["length_unit"]
        if not isinstance(unit, str) or not (unit == "mm" or unit == "inch"):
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
        fac = 1000 if unit == "mm" else 25400
        return {
            "task_id": tid,
            "status": "valid",
            "length_unit": unit,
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

    def chk_mesh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = ("unit", "vertices", "edges", "triangles", "boundary_edges", "nonmanifold_edges", "signed_volume_um3", "bbox_x", "bbox_y", "bbox_z")
        gone = [k for k in need if k not in d or d[k] is None]
        if gone:
            return u.need(tid, gone)
        unit = d["unit"]
        if not isinstance(unit, str) or unit not in ("inch", "mm"):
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

    def chk_rough(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = ("ra_pm", "process")
        gone = [k for k in need if k not in d or d[k] is None]
        if gone:
            return u.need(tid, gone)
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

    def chk_takt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = ("demand_units", "available_s", "elems")
        gone = [k for k in need if k not in d or d[k] is None]
        if gone:
            return u.need(tid, gone)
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

    def chk_thermo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = ("surface_mm2", "footprint_mm2", "gauge_um", "spec_um", "corner_pct")
        gone = [k for k in need if k not in d or d[k] is None]
        if gone:
            return u.need(tid, gone)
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

    CHECK_FNS = {
        "mfg-step-ap214-tree-unit-qa": chk_step,
        "mfg-stl-3mf-manifold-check": chk_mesh,
        "mfg-surface-roughness-ra-rz": chk_rough,
        "mfg-takt-line-balance-yamazumi": chk_takt,
        "mfg-thermoform-draw-ratio-calc": chk_thermo,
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
