#!/usr/bin/env python3
"""Deterministic renderer for mfg-dbe-mbe-wbe-participation."""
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
  "mfg-dbe-mbe-wbe-participation": "mfg-dbe-mbe-wbe-participation",
  "mfg-door-hardware-schedule-qa": "mfg-door-hardware-schedule-qa",
  "mfg-driven-pile-blowcount-log": "mfg-driven-pile-blowcount-log",
  "mfg-earthwork-cut-fill-swell": "mfg-earthwork-cut-fill-swell",
  "mfg-elevator-hoistway-plumb-qa": "mfg-elevator-hoistway-plumb-qa",
  "mfg-hvac-tab-air-water-balance": "mfg-hvac-tab-air-water-balance",
  "mfg-hx-lmtd-fouling-perf-audit": "mfg-hx-lmtd-fouling-perf-audit",
  "mfg-hydronic-gpm-expansion-tank": "mfg-hydronic-gpm-expansion-tank",
  "mfg-iecc-lighting-lpd-watt-qa": "mfg-iecc-lighting-lpd-watt-qa",
  "mfg-iecc-pipe-insulation-takeoff": "mfg-iecc-pipe-insulation-takeoff",
  "mfg-masonry-prism-mortar-psi-qa": "mfg-masonry-prism-mortar-psi-qa",
  "mfg-medgas-brazing-pressure-test": "mfg-medgas-brazing-pressure-test",
  "mfg-megger-ir-ground-fall-test": "mfg-megger-ir-ground-fall-test",
  "mfg-millwork-field-measure-delta": "mfg-millwork-field-measure-delta",
  "mfg-monument-sign-footing-led": "mfg-monument-sign-footing-led",
  "mfg-scaffold-tag-wind-log-audit": "mfg-scaffold-tag-wind-log-audit",
  "mfg-scaffolding-bay-plank-bom": "mfg-scaffolding-bay-plank-bom",
  "mfg-selective-demo-salvage-tie": "mfg-selective-demo-salvage-tie",
  "mfg-sewage-ejector-pump-tdh-calc": "mfg-sewage-ejector-pump-tdh-calc",
  "mfg-shotcrete-gunite-rebound-cy": "mfg-shotcrete-gunite-rebound-cy"
}
REQ_FIELDS = {
  "mfg-dbe-mbe-wbe-participation": [
    "goal_pct",
    "commitment_cents"
  ],
  "mfg-door-hardware-schedule-qa": [
    "expected_doors"
  ],
  "mfg-driven-pile-blowcount-log": [
    "hammer_energy_ftlb",
    "stroke_in",
    "set_mils"
  ],
  "mfg-earthwork-cut-fill-swell": [
    "length_ft",
    "cut_start_sf",
    "cut_end_sf",
    "fill_start_sf",
    "fill_end_sf",
    "swell_pct",
    "shrink_pct",
    "truck_capacity_cy"
  ],
  "mfg-elevator-hoistway-plumb-qa": [
    "spec_width_in",
    "spec_depth_in",
    "readings",
    "pit_depth_in",
    "sump",
    "ladder",
    "gfci",
    "disconnect"
  ],
  "mfg-hvac-tab-air-water-balance": [
    "fan_design_cfm",
    "fan_actual_cfm"
  ],
  "mfg-hx-lmtd-fouling-perf-audit": [
    "hot_gpm",
    "hot_tin_f",
    "hot_tout_f",
    "cold_gpm",
    "cold_tin_f",
    "cold_tout_f",
    "design_ua_btu_hr_f"
  ],
  "mfg-hydronic-gpm-expansion-tank": [
    "btu_hr",
    "delta_t_f",
    "pipe_diameter_in",
    "system_gal",
    "expansion_bps"
  ],
  "mfg-iecc-lighting-lpd-watt-qa": [
    "area_sqft",
    "allowance_lpd_x100",
    "fixtures"
  ],
  "mfg-iecc-pipe-insulation-takeoff": [
    "project_id"
  ],
  "mfg-masonry-prism-mortar-psi-qa": [
    "f_m_spec_psi"
  ],
  "mfg-medgas-brazing-pressure-test": [
    "start_psi",
    "end_psi",
    "start_temp_f",
    "end_temp_f",
    "duration_hours",
    "purge_signed"
  ],
  "mfg-megger-ir-ground-fall-test": [
    "min_mohm",
    "ground_limit_ohm"
  ],
  "mfg-millwork-field-measure-delta": [
    "field_width_mm",
    "shop_width_mm",
    "field_height_mm",
    "shop_height_mm",
    "plumb_deviation_mm",
    "shim_allowance_mm",
    "scribe_allowance_mm"
  ],
  "mfg-monument-sign-footing-led": [
    "width_in",
    "height_in",
    "wind_psf",
    "pier_dia_in",
    "pier_depth_ft",
    "pier_count",
    "led_module_watts",
    "module_grid_w",
    "module_grid_h",
    "psu_watts"
  ],
  "mfg-scaffold-tag-wind-log-audit": [
    "shift_date",
    "shift_start"
  ],
  "mfg-scaffolding-bay-plank-bom": [
    "length_ft",
    "height_ft",
    "bay_width_ft",
    "frame_height_in",
    "plank_ft"
  ],
  "mfg-selective-demo-salvage-tie": [
    "landfill_tons",
    "dump_rate_cents_per_ton",
    "ferrous_lb",
    "ferrous_cents_per_lb",
    "copper_lb",
    "copper_cents_per_lb"
  ],
  "mfg-sewage-ejector-pump-tdh-calc": [
    "static_lift_ft",
    "friction_head_ft",
    "inflow_gpm",
    "pump_gpm",
    "pipe_d_in"
  ],
  "mfg-shotcrete-gunite-rebound-cy": [
    "length_ft",
    "height_ft",
    "thickness_in",
    "rebound_pct",
    "sheet_length_ft",
    "sheet_width_ft"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-dbe-mbe-wbe-participation": [
    "commitment_cents",
    "goal_pct",
    "payments",
    "payments_csv"
  ],
  "mfg-door-hardware-schedule-qa": [
    "doors",
    "doors_csv",
    "expected_doors"
  ],
  "mfg-driven-pile-blowcount-log": [
    "hammer_energy_ftlb",
    "set_mils",
    "stroke_in"
  ],
  "mfg-earthwork-cut-fill-swell": [
    "cut_end_sf",
    "cut_start_sf",
    "fill_end_sf",
    "fill_start_sf",
    "length_ft",
    "shrink_pct",
    "swell_pct",
    "truck_capacity_cy"
  ],
  "mfg-elevator-hoistway-plumb-qa": [
    "disconnect",
    "gfci",
    "ladder",
    "pit_depth_in",
    "readings",
    "spec_depth_in",
    "spec_width_in",
    "sump"
  ],
  "mfg-hvac-tab-air-water-balance": [
    "fan_actual_cfm",
    "fan_design_cfm",
    "rows",
    "rows_csv"
  ],
  "mfg-hx-lmtd-fouling-perf-audit": [
    "cold_gpm",
    "cold_tin_f",
    "cold_tout_f",
    "design_ua_btu_hr_f",
    "hot_gpm",
    "hot_tin_f",
    "hot_tout_f"
  ],
  "mfg-hydronic-gpm-expansion-tank": [
    "btu_hr",
    "delta_t_f",
    "expansion_bps",
    "pipe_diameter_in",
    "system_gal"
  ],
  "mfg-iecc-lighting-lpd-watt-qa": [
    "allowance_lpd_x100",
    "area_sqft",
    "fixtures"
  ],
  "mfg-iecc-pipe-insulation-takeoff": [
    "project_id",
    "segments",
    "segments_csv"
  ],
  "mfg-masonry-prism-mortar-psi-qa": [
    "f_m_spec_psi",
    "prisms",
    "prisms_csv"
  ],
  "mfg-medgas-brazing-pressure-test": [
    "duration_hours",
    "end_psi",
    "end_temp_f",
    "purge_signed",
    "start_psi",
    "start_temp_f"
  ],
  "mfg-megger-ir-ground-fall-test": [
    "ground_limit_ohm",
    "min_mohm",
    "readings",
    "readings_csv"
  ],
  "mfg-millwork-field-measure-delta": [
    "field_height_mm",
    "field_width_mm",
    "plumb_deviation_mm",
    "scribe_allowance_mm",
    "shim_allowance_mm",
    "shop_height_mm",
    "shop_width_mm"
  ],
  "mfg-monument-sign-footing-led": [
    "height_in",
    "led_module_watts",
    "module_grid_h",
    "module_grid_w",
    "pier_count",
    "pier_depth_ft",
    "pier_dia_in",
    "psu_watts",
    "width_in",
    "wind_psf"
  ],
  "mfg-scaffold-tag-wind-log-audit": [
    "rows",
    "rows_csv",
    "shift_date",
    "shift_start"
  ],
  "mfg-scaffolding-bay-plank-bom": [
    "bay_width_ft",
    "frame_height_in",
    "height_ft",
    "length_ft",
    "plank_ft"
  ],
  "mfg-selective-demo-salvage-tie": [
    "copper_cents_per_lb",
    "copper_lb",
    "dump_rate_cents_per_ton",
    "ferrous_cents_per_lb",
    "ferrous_lb",
    "landfill_tons"
  ],
  "mfg-sewage-ejector-pump-tdh-calc": [
    "friction_head_ft",
    "inflow_gpm",
    "pipe_d_in",
    "pump_gpm",
    "static_lift_ft"
  ],
  "mfg-shotcrete-gunite-rebound-cy": [
    "height_ft",
    "length_ft",
    "rebound_pct",
    "sheet_length_ft",
    "sheet_width_ft",
    "thickness_in"
  ]
}.items()}
CSV_MODES = {
  "mfg-dbe-mbe-wbe-participation": [
    "payments",
    "payments_csv"
  ],
  "mfg-door-hardware-schedule-qa": [
    "doors",
    "doors_csv"
  ],
  "mfg-hvac-tab-air-water-balance": [
    "rows",
    "rows_csv"
  ],
  "mfg-iecc-pipe-insulation-takeoff": [
    "segments",
    "segments_csv"
  ],
  "mfg-masonry-prism-mortar-psi-qa": [
    "prisms",
    "prisms_csv"
  ],
  "mfg-megger-ir-ground-fall-test": [
    "readings",
    "readings_csv"
  ],
  "mfg-scaffold-tag-wind-log-audit": [
    "rows",
    "rows_csv"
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
    def render_dbe(tid, d, u):
        allowed = ("goal_pct", "commitment_cents", "payments", "payments_csv")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        miss = []
        if "goal_pct" not in d or d.get("goal_pct") is None:
            miss.append("goal_pct")
        if "commitment_cents" not in d or d.get("commitment_cents") is None:
            miss.append("commitment_cents")
        if miss:
            return u.need(tid, sorted(miss))
        goal = u.int_in(d.get("goal_pct"), 0, 100)
        commitment = u.int_in(d.get("commitment_cents"), 1, 10**12)
        if goal is None or commitment is None:
            return u.inv(tid, "bad_input")
        rows = []
        if "payments" in d and d.get("payments") is not None:
            raw = d.get("payments")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                for k in it:
                    if not isinstance(k, str) or k not in ("tier", "amount_cents", "certified"):
                        return u.inv(tid, "bad_input")
                if "tier" not in it or "amount_cents" not in it or "certified" not in it:
                    return u.inv(tid, "bad_input")
                tier = it.get("tier")
                if not isinstance(tier, str) or tier not in ("sub", "mfg", "dealer"):
                    return u.inv(tid, "bad_input")
                amt = u.int_in(it.get("amount_cents"), 0, 10**12)
                cert = it.get("certified")
                if amt is None or type(cert) is not bool:
                    return u.inv(tid, "bad_input")
                rows.append((tier, amt, cert))
        elif "payments_csv" in d and d.get("payments_csv") is not None:
            raw = d.get("payments_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("tier", "amount_cents", "certified"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_input")
                if not isinstance(row[0], str) or not isinstance(row[1], str) or not isinstance(row[2], str):
                    return u.inv(tid, "bad_input")
                tier = row[0].strip().lower()
                if tier not in ("sub", "mfg", "dealer"):
                    return u.inv(tid, "bad_input")
                amt = u.csv_int(row[1], 0, 10**12)
                cert = u.csv_bool(row[2])
                if amt is None or cert is None:
                    return u.inv(tid, "bad_input")
                rows.append((tier, amt, cert))
        else:
            return u.need(tid, ["payments_csv", "payments"])
        credited = 0
        for tier, amt, cert in rows:
            if cert:
                if tier == "dealer":
                    credited += u.div_he(amt * 60, 100)
                else:
                    credited += amt
        pct = u.div_he(credited * 100, commitment)
        return {
            "task_id": tid,
            "status": "valid",
            "verified_pct": pct,
            "credited_cents": credited,
            "compliant": pct >= goal,
        }

    def render_door(tid, d, u):
        allowed = ("expected_doors", "doors", "doors_csv")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        if "expected_doors" not in d or d.get("expected_doors") is None:
            return u.need(tid, ["expected_doors"])
        expected = u.int_in(d.get("expected_doors"), 0, 50)
        if expected is None:
            return u.inv(tid, "bad_input")
        keys = ("fire_rating", "closer", "latch", "handing", "frame_hand")
        rows = []
        if "doors" in d and d.get("doors") is not None:
            raw = d.get("doors")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                for k in it:
                    if not isinstance(k, str) or k not in keys:
                        return u.inv(tid, "bad_input")
                for k in keys:
                    if k not in it:
                        return u.inv(tid, "bad_input")
                fr = u.int_in(it.get("fire_rating"), 0, 90)
                if fr is None or fr not in (0, 20, 45, 60, 90):
                    return u.inv(tid, "bad_input")
                cl = it.get("closer")
                la = it.get("latch")
                hd = it.get("handing")
                fh = it.get("frame_hand")
                if type(cl) is not bool or type(la) is not bool:
                    return u.inv(tid, "bad_input")
                if not isinstance(hd, str) or hd not in ("left", "right"):
                    return u.inv(tid, "bad_input")
                if not isinstance(fh, str) or fh not in ("left", "right"):
                    return u.inv(tid, "bad_input")
                rows.append((fr, cl, la, hd, fh))
        elif "doors_csv" in d and d.get("doors_csv") is not None:
            raw = d.get("doors_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, keys, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                for cell in row:
                    if not isinstance(cell, str):
                        return u.inv(tid, "bad_input")
                fr = u.csv_int(row[0], 0, 90)
                if fr is None or fr not in (0, 20, 45, 60, 90):
                    return u.inv(tid, "bad_input")
                cl = u.csv_bool(row[1])
                la = u.csv_bool(row[2])
                hd = row[3].strip().lower()
                fh = row[4].strip().lower()
                if cl is None or la is None:
                    return u.inv(tid, "bad_input")
                if hd not in ("left", "right") or fh not in ("left", "right"):
                    return u.inv(tid, "bad_input")
                rows.append((fr, cl, la, hd, fh))
        else:
            return u.need(tid, ["doors_csv", "doors"])
        if len(rows) != expected:
            return u.inv(tid, "bad_input")
        violations = 0
        for fr, cl, la, hd, fh in rows:
            if fr in (20, 45, 60, 90) and ((not cl) or (not la) or hd != fh):
                violations += 1
        return {
            "task_id": tid,
            "status": "valid",
            "doors": len(rows),
            "violations": violations,
            "compliant": violations == 0,
        }

    def render_pile(tid, d, u):
        allowed = ("hammer_energy_ftlb", "stroke_in", "set_mils")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        miss = [f for f in allowed if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, sorted(miss))
        e = u.int_in(d.get("hammer_energy_ftlb"), 1, 1000000)
        s = u.int_in(d.get("stroke_in"), 1, 240)
        m = u.int_in(d.get("set_mils"), 1, 1000)
        if e is None or s is None or m is None:
            return u.inv(tid, "bad_input")
        cap = u.div_he(2 * e, m + 100)
        bpf = u.div_he(12000, m)
        return {
            "task_id": tid,
            "status": "valid",
            "capacity_kips": cap,
            "blows_per_ft": bpf,
        }

    def render_earth(tid, d, u):
        allowed = (
            "length_ft", "cut_start_sf", "cut_end_sf",
            "fill_start_sf", "fill_end_sf", "swell_pct",
            "shrink_pct", "truck_capacity_cy",
        )
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        miss = [f for f in allowed if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, sorted(miss))
        length = u.int_in(d.get("length_ft"), 1, 100000)
        cs = u.int_in(d.get("cut_start_sf"), 0, 10000000)
        ce = u.int_in(d.get("cut_end_sf"), 0, 10000000)
        fs = u.int_in(d.get("fill_start_sf"), 0, 10000000)
        fe = u.int_in(d.get("fill_end_sf"), 0, 10000000)
        sw = u.int_in(d.get("swell_pct"), 0, 100)
        sh = u.int_in(d.get("shrink_pct"), 0, 99)
        tc = u.int_in(d.get("truck_capacity_cy"), 1, 100)
        if None in (length, cs, ce, fs, fe, sw, sh, tc):
            return u.inv(tid, "bad_input")
        cut_bank = u.div_he((cs + ce) * length, 54)
        fill_bank = u.div_he((fs + fe) * length, 54)
        fill_req_bcy = u.div_he(fill_bank * 100, 100 - sh)
        net_bcy = cut_bank - fill_req_bcy
        export_cy = u.div_he(net_bcy * (100 + sw), 100) if net_bcy > 0 else 0
        import_cy = u.div_he((-net_bcy) * (100 + sw), 100) if net_bcy < 0 else 0
        haul_cy = export_cy + import_cy
        loads = 0 if haul_cy == 0 else (haul_cy + tc - 1) // tc
        return {
            "task_id": tid,
            "status": "valid",
            "cut_bank_cy": cut_bank,
            "fill_bank_cy": fill_bank,
            "export_cy": export_cy,
            "import_cy": import_cy,
            "truckloads": loads,
        }

    def render_elev(tid, d, u):
        req = (
            "spec_width_in", "spec_depth_in", "readings", "pit_depth_in",
            "sump", "ladder", "gfci", "disconnect",
        )
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in req:
                return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, sorted(miss))
        spec_w = u.int_in(d.get("spec_width_in"), 1, 1000)
        spec_d = u.int_in(d.get("spec_depth_in"), 1, 1000)
        pit = u.int_in(d.get("pit_depth_in"), 0, 1000)
        if spec_w is None or spec_d is None or pit is None:
            return u.inv(tid, "bad_input")
        flags = []
        for name in ("sump", "ladder", "gfci", "disconnect"):
            val = d.get(name)
            if type(val) is not bool:
                return u.inv(tid, "bad_input")
            flags.append(val)
        readings = d.get("readings")
        if not isinstance(readings, list) or len(readings) < 1 or len(readings) > 50:
            return u.inv(tid, "bad_input")
        plumb_ok = True
        max_dev = 0
        for item in readings:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            for k in item:
                if not isinstance(k, str) or k not in ("w", "d"):
                    return u.inv(tid, "bad_input")
            if "w" not in item or "d" not in item:
                return u.inv(tid, "bad_input")
            w = u.int_in(item.get("w"), 1, 1000)
            dep = u.int_in(item.get("d"), 1, 1000)
            if w is None or dep is None:
                return u.inv(tid, "bad_input")
            dw = abs(w - spec_w)
            dd = abs(dep - spec_d)
            if dw > max_dev:
                max_dev = dw
            if dd > max_dev:
                max_dev = dd
            if dw > 1 or dd > 1:
                plumb_ok = False
        pit_ok = pit >= 48
        checklist_ok = flags[0] and flags[1] and flags[2] and flags[3]
        return {
            "task_id": tid,
            "status": "valid",
            "plumb_ok": plumb_ok,
            "pit_ok": pit_ok,
            "checklist_ok": checklist_ok,
            "compliant": plumb_ok and pit_ok and checklist_ok,
            "max_deviation_in": max_dev,
        }

    RENDER_FNS = {
        "mfg-dbe-mbe-wbe-participation": render_dbe,
        "mfg-door-hardware-schedule-qa": render_door,
        "mfg-driven-pile-blowcount-log": render_pile,
        "mfg-earthwork-cut-fill-swell": render_earth,
        "mfg-elevator-hoistway-plumb-qa": render_elev,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_hvac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("fan_design_cfm", "fan_actual_cfm") if k not in d or d[k] is None]
        if (d.get("rows") is None) and (d.get("rows_csv") is None):
            missing.append("rows")
        if missing:
            return u.need(tid, sorted(missing))
        fd = u.int_in(d.get("fan_design_cfm"), 1, 10000000)
        fa = u.int_in(d.get("fan_actual_cfm"), 1, 10000000)
        if fd is None or fa is None:
            return u.inv(tid, "bad_field")
        items = []
        if d.get("rows") is not None:
            rows = d["rows"]
            if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_field")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_field")
                un = u.str_id(r.get("unit"), 80)
                de = u.int_in(r.get("design_cfm"), 1, 10000000)
                ac = u.int_in(r.get("actual_cfm"), 0, 10000000)
                if un is None or de is None or ac is None:
                    return u.inv(tid, "bad_field")
                items.append((de, ac))
        else:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            rows = u.parse_csv(raw, ("unit", "design_cfm", "actual_cfm"), max_rows=50)
            if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_field")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 3:
                    return u.inv(tid, "bad_field")
                un = u.str_id(r[0], 80)
                de = u.csv_int(r[1], 1, 10000000)
                ac = u.csv_int(r[2], 0, 10000000)
                if un is None or de is None or ac is None:
                    return u.inv(tid, "bad_field")
                items.append((de, ac))
        dt = sum(x[0] for x in items)
        at = sum(x[1] for x in items)
        if at <= 0:
            return u.inv(tid, "bad_field")
        flags, maxb = 0, 0
        for de, ac in items:
            b = u.div_he((ac - de) * 10000, de)
            ab = -b if b < 0 else b
            if ab > maxb:
                maxb = ab
            if ab > 1000:
                flags += 1
        tb = u.div_he((at - dt) * 10000, dt)
        fva = u.div_he((fa - at) * 10000, at)
        fvd = u.div_he((fd - dt) * 10000, dt)
        bal = flags == 0 and abs(tb) <= 1000 and abs(fva) <= 1000 and abs(fvd) <= 1000
        return {"task_id": tid, "status": "valid", "units": len(items), "design_total_cfm": dt,
                "actual_total_cfm": at, "total_dev_bps": tb, "flagged": flags,
                "max_abs_dev_bps": maxb, "fan_vs_actual_bps": fva,
                "fan_vs_design_bps": fvd, "balanced": bal}

    def fn_render_hx(tid, d, u):
        from decimal import Decimal, localcontext, ROUND_HALF_EVEN
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("hot_gpm", "hot_tin_f", "hot_tout_f", "cold_gpm", "cold_tin_f", "cold_tout_f", "design_ua_btu_hr_f")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        hg = u.int_in(d.get("hot_gpm"), 1, 10000000)
        hi = u.int_in(d.get("hot_tin_f"), -100, 2000)
        ho = u.int_in(d.get("hot_tout_f"), -100, 2000)
        cg = u.int_in(d.get("cold_gpm"), 1, 10000000)
        ci = u.int_in(d.get("cold_tin_f"), -100, 2000)
        co = u.int_in(d.get("cold_tout_f"), -100, 2000)
        dua = u.int_in(d.get("design_ua_btu_hr_f"), 1, 1000000000000)
        if None in (hg, hi, ho, cg, ci, co, dua):
            return u.inv(tid, "bad_field")
        if not (hi > ho and co > ci):
            return u.inv(tid, "bad_field")
        dt1, dt2 = hi - co, ho - ci
        if dt1 <= 0 or dt2 <= 0:
            return u.inv(tid, "bad_field")
        qh = 500 * hg * (hi - ho)
        qc = 500 * cg * (co - ci)
        if qh <= 0 or qc <= 0:
            return u.inv(tid, "bad_field")
        qref = qh if qh >= qc else qc
        bal_bps = u.div_he(abs(qh - qc) * 10000, qref)
        avg_q = u.div_he(qh + qc, 2)
        if dt1 == dt2:
            lm_milli = dt1 * 1000
        else:
            with localcontext() as ctx:
                ctx.prec = 30
                d1, d2 = Decimal(dt1), Decimal(dt2)
                lv = ctx.divide(d1, d2).ln()
                lm = ctx.divide(d1 - d2, lv)
                lm_milli = int((lm * 1000).to_integral_value(rounding=ROUND_HALF_EVEN))
        if lm_milli <= 0:
            return u.inv(tid, "bad_field")
        ua_actual = u.div_he(avg_q * 1000, lm_milli)
        ua_dev = u.div_he((ua_actual - dua) * 10000, dua)
        return {"task_id": tid, "status": "valid", "q_hot_btu_hr": qh, "q_cold_btu_hr": qc,
                "balance_bps": bal_bps, "balance_ok": bal_bps <= 500, "avg_q_btu_hr": avg_q,
                "lmtd_x1000_f": lm_milli, "ua_actual_btu_hr_f": ua_actual,
                "design_ua_btu_hr_f": dua, "ua_dev_bps": ua_dev, "ua_meets": ua_actual >= dua}

    def fn_render_hydronic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("btu_hr", "delta_t_f", "pipe_diameter_in", "system_gal", "expansion_bps")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        btu = u.int_in(d.get("btu_hr"), 1, 1000000000000)
        dt = u.int_in(d.get("delta_t_f"), 1, 500)
        dia = u.int_in(d.get("pipe_diameter_in"), 1, 60)
        sysg = u.int_in(d.get("system_gal"), 1, 10000000)
        exp = u.int_in(d.get("expansion_bps"), 1, 10000)
        if None in (btu, dt, dia, sysg, exp):
            return u.inv(tid, "bad_field")
        gpm_milli = u.div_he(btu * 1000, 500 * dt)
        fps_milli = u.div_he(gpm_milli * 817, 2000 * dia * dia)
        accept_x100 = u.div_he(sysg * exp, 100)
        return {"task_id": tid, "status": "valid", "gpm_milli": gpm_milli, "fps_milli": fps_milli,
                "fps_in_range": 1500 <= fps_milli <= 4000, "acceptance_gal_x100": accept_x100}

    def fn_render_lighting(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("area_sqft", "allowance_lpd_x100", "fixtures")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        area = u.int_in(d.get("area_sqft"), 1, 10000000)
        allow = u.int_in(d.get("allowance_lpd_x100"), 1, 100000)
        fixtures = d.get("fixtures")
        if area is None or allow is None or not isinstance(fixtures, list) or not (1 <= len(fixtures) <= 50):
            return u.inv(tid, "bad_field")
        total = 0
        for f in fixtures:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_field")
            w = u.int_in(f.get("watts"), 0, 1000000)
            q = u.int_in(f.get("qty"), 1, 1000000)
            if w is None or q is None:
                return u.inv(tid, "bad_field")
            total += w * q
        lpd = u.div_he(total * 100, area)
        return {"task_id": tid, "status": "valid", "fixtures": len(fixtures), "total_watts": total,
                "area_sqft": area, "realized_lpd_x100": lpd, "allowance_lpd_x100": allow,
                "compliant": lpd <= allow}

    def fn_render_pipe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "project_id" not in d or d["project_id"] is None:
            missing.append("project_id")
        if d.get("segments") is None and d.get("segments_csv") is None:
            missing.append("segments")
        if missing:
            return u.need(tid, sorted(missing))
        if u.str_id(d.get("project_id"), 80) is None:
            return u.inv(tid, "bad_field")
        rows = []
        if d.get("segments") is not None:
            src = d["segments"]
            if not isinstance(src, list) or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_field")
            for r in src:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_field")
                ips = u.int_in(r.get("ips"), 1, 48)
                tf = u.int_in(r.get("temp_f"), 40, 1000)
                lf = u.int_in(r.get("length_ft"), 1, 1000000)
                fit = u.int_in(r.get("fittings"), 0, 10000)
                if None in (ips, tf, lf, fit):
                    return u.inv(tid, "bad_field")
                rows.append((ips, tf, lf, fit))
        else:
            raw = d.get("segments_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(raw, ("ips", "temp_f", "length_ft", "fittings"), max_rows=50)
            if not isinstance(parsed, list) or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "bad_field")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_field")
                ips = u.csv_int(r[0], 1, 48)
                tf = u.csv_int(r[1], 40, 1000)
                lf = u.csv_int(r[2], 1, 1000000)
                fit = u.csv_int(r[3], 0, 10000)
                if None in (ips, tf, lf, fit):
                    return u.inv(tid, "bad_field")
                rows.append((ips, tf, lf, fit))
        total_lf = 0
        elast = 0
        fiber = 0
        jackets = 0
        max_th = 0
        th_len = 0
        for ips, tf, lf, fit in rows:
            if tf >= 251:
                th = 300 if ips <= 2 else 400
                is_fiber = True
            elif tf >= 201:
                th = 250 if ips <= 2 else 300
                is_fiber = True
            elif tf >= 141:
                th = 150 if ips <= 2 else 200
                is_fiber = False
            elif tf >= 100:
                th = 100 if ips <= 2 else 150
                is_fiber = False
            else:
                th = 50 if ips <= 2 else 100
                is_fiber = False
            total_lf += lf
            if is_fiber:
                fiber += lf
            else:
                elast += lf
            jackets += fit
            if th > max_th:
                max_th = th
            th_len += lf * th
        return {"task_id": tid, "status": "valid", "segments": len(rows), "total_length_ft": total_lf,
                "elastomeric_ft": elast, "fiberglass_ft": fiber, "fitting_jackets": jackets,
                "max_thickness_x100": max_th, "thickness_length_x100": th_len}

    RENDER_FNS = {
        "mfg-hvac-tab-air-water-balance": fn_render_hvac,
        "mfg-hx-lmtd-fouling-perf-audit": fn_render_hx,
        "mfg-hydronic-gpm-expansion-tank": fn_render_hydronic,
        "mfg-iecc-lighting-lpd-watt-qa": fn_render_lighting,
        "mfg-iecc-pipe-insulation-takeoff": fn_render_pipe,
    }
    return RENDER_FNS


def _init_b2():
    def r_masonry(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if "f_m_spec_psi" not in d or d.get("f_m_spec_psi") is None:
            miss.append("f_m_spec_psi")
        has_csv = "prisms_csv" in d and d.get("prisms_csv") is not None
        has_json = "prisms" in d and d.get("prisms") is not None
        if not has_csv and not has_json:
            miss.append("prisms_csv")
        if miss:
            return u.need(tid, miss)
        f_m = u.int_in(d.get("f_m_spec_psi"), 100, 20000)
        if f_m is None:
            return u.inv(tid, "invalid_masonry_input")
        vals = []
        if has_csv:
            raw = d.get("prisms_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_masonry_input")
            rows = u.parse_csv(raw, ("prism_id", "h_in", "t_in", "load_lb", "area_in2"), max_rows=50)
            if not isinstance(rows, list) or len(rows) < 1:
                return u.inv(tid, "invalid_masonry_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "invalid_masonry_input")
                h = u.csv_int(row[1], 10, 1000)
                t = u.csv_int(row[2], 1, 100)
                load = u.csv_int(row[3], 100, 10000000)
                area = u.csv_int(row[4], 1, 10000)
                if h is None or t is None or load is None or area is None:
                    return u.inv(tid, "invalid_masonry_input")
                vals.append((h, t, load, area))
        else:
            prisms = d.get("prisms")
            if not isinstance(prisms, list) or len(prisms) < 1:
                return u.inv(tid, "invalid_masonry_input")
            for item in prisms:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_masonry_input")
                h = u.int_in(item.get("h_in"), 10, 1000)
                t = u.int_in(item.get("t_in"), 1, 100)
                load = u.int_in(item.get("load_lb"), 100, 10000000)
                area = u.int_in(item.get("area_in2"), 1, 10000)
                if h is None or t is None or load is None or area is None:
                    return u.inv(tid, "invalid_masonry_input")
                vals.append((h, t, load, area))
        psi_list = []
        for h, t, load, area in vals:
            ht = u.div_he(h * 10, t)
            if ht <= 13:
                fac = 75
            elif ht <= 15:
                fac = 86
            elif ht <= 20:
                fac = 100
            elif ht <= 25:
                fac = 104
            elif ht <= 30:
                fac = 107
            elif ht <= 35:
                fac = 110
            elif ht <= 40:
                fac = 112
            elif ht <= 45:
                fac = 114
            else:
                fac = 115
            psi_list.append(u.div_he(load * fac, area * 100))
        n = len(psi_list)
        total = 0
        for p in psi_list:
            total += p
        avg = u.div_he(total, n)
        return {"task_id": tid, "status": "valid", "prism_count": n, "avg_psi": avg, "min_psi": min(psi_list), "max_psi": max(psi_list), "pass": avg >= f_m}

    def r_medgas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("start_psi", "end_psi", "start_temp_f", "end_temp_f", "duration_hours", "purge_signed")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        start_psi = u.int_in(d.get("start_psi"), 150, 1000)
        end_psi = u.int_in(d.get("end_psi"), 0, 1000)
        t1 = u.int_in(d.get("start_temp_f"), -20, 130)
        t2 = u.int_in(d.get("end_temp_f"), -20, 130)
        dur = u.int_in(d.get("duration_hours"), 1, 48)
        purge = d.get("purge_signed")
        if start_psi is None or end_psi is None or t1 is None or t2 is None or dur is None or not isinstance(purge, bool):
            return u.inv(tid, "invalid_medgas_input")
        p1_abs10 = start_psi * 10 + 147
        exp_abs10 = u.div_he(p1_abs10 * (t2 + 460), t1 + 460)
        act_abs10 = end_psi * 10 + 147
        decay10 = exp_abs10 - act_abs10
        pressure_ok = decay10 <= 10
        duration_ok = dur >= 24
        purge_ok = purge is True
        return {"task_id": tid, "status": "valid", "corrected_decay_tenths": decay10, "pressure_ok": pressure_ok, "duration_ok": duration_ok, "purge_ok": purge_ok, "pass": pressure_ok and duration_ok and purge_ok}

    def r_megger(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if "min_mohm" not in d or d.get("min_mohm") is None:
            miss.append("min_mohm")
        if "ground_limit_ohm" not in d or d.get("ground_limit_ohm") is None:
            miss.append("ground_limit_ohm")
        has_csv = "readings_csv" in d and d.get("readings_csv") is not None
        has_json = "readings" in d and d.get("readings") is not None
        if not has_csv and not has_json:
            miss.append("readings_csv")
        if miss:
            return u.need(tid, miss)
        min_mohm = u.int_in(d.get("min_mohm"), 1, 100000)
        glimit = u.int_in(d.get("ground_limit_ohm"), 1, 25)
        if min_mohm is None or glimit is None:
            return u.inv(tid, "invalid_megger_input")
        vals = []
        if has_csv:
            raw = d.get("readings_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_megger_input")
            rows = u.parse_csv(raw, ("test_id", "insulation_mohm", "temp_c", "ground_ohm"), max_rows=50)
            if not isinstance(rows, list) or len(rows) < 1:
                return u.inv(tid, "invalid_megger_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "invalid_megger_input")
                ins = u.csv_int(row[1], 1, 1000000)
                temp = u.csv_int(row[2], 0, 50)
                grd = u.csv_int(row[3], 0, 10000)
                if ins is None or temp is None or grd is None:
                    return u.inv(tid, "invalid_megger_input")
                vals.append((ins, temp, grd))
        else:
            readings = d.get("readings")
            if not isinstance(readings, list) or len(readings) < 1:
                return u.inv(tid, "invalid_megger_input")
            for item in readings:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_megger_input")
                ins = u.int_in(item.get("insulation_mohm"), 1, 1000000)
                temp = u.int_in(item.get("temp_c"), 0, 50)
                grd = u.int_in(item.get("ground_ohm"), 0, 10000)
                if ins is None or temp is None or grd is None:
                    return u.inv(tid, "invalid_megger_input")
                vals.append((ins, temp, grd))
        facs = {0: 25, 5: 35, 10: 50, 15: 71, 20: 100, 25: 141, 30: 200, 35: 283, 40: 400, 45: 566, 50: 800}
        min_corr = None
        max_g = 0
        for ins, temp, grd in vals:
            bucket = ((temp + 2) // 5) * 5
            if bucket < 0:
                bucket = 0
            if bucket > 50:
                bucket = 50
            corr = u.div_he(ins * facs[bucket], 100)
            if min_corr is None or corr < min_corr:
                min_corr = corr
            if grd > max_g:
                max_g = grd
        ir_ok = min_corr >= min_mohm
        ground_ok = max_g <= glimit
        return {"task_id": tid, "status": "valid", "reading_count": len(vals), "min_corrected_mohm": min_corr, "max_ground_ohm": max_g, "ir_ok": ir_ok, "ground_ok": ground_ok, "pass": ir_ok and ground_ok}

    def r_millwork(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("field_width_mm", "shop_width_mm", "field_height_mm", "shop_height_mm", "plumb_deviation_mm", "shim_allowance_mm", "scribe_allowance_mm")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        fw = u.int_in(d.get("field_width_mm"), 100, 20000)
        sw = u.int_in(d.get("shop_width_mm"), 100, 20000)
        fh = u.int_in(d.get("field_height_mm"), 100, 20000)
        sh = u.int_in(d.get("shop_height_mm"), 100, 20000)
        pl = u.int_in(d.get("plumb_deviation_mm"), -100, 100)
        shim = u.int_in(d.get("shim_allowance_mm"), 0, 100)
        scribe = u.int_in(d.get("scribe_allowance_mm"), 0, 100)
        if fw is None or sw is None or fh is None or sh is None or pl is None or shim is None or scribe is None:
            return u.inv(tid, "invalid_millwork_input")
        wdelta = fw - sw
        hdelta = fh - sh
        allow = shim + scribe
        wok = abs(wdelta) <= allow
        hok = abs(hdelta) <= allow
        pok = abs(pl) <= scribe
        return {"task_id": tid, "status": "valid", "width_delta_mm": wdelta, "height_delta_mm": hdelta, "plumb_delta_mm": pl, "width_ok": wok, "height_ok": hok, "plumb_ok": pok, "pass": wok and hok and pok}

    def r_sign(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("width_in", "height_in", "wind_psf", "pier_dia_in", "pier_depth_ft", "pier_count", "led_module_watts", "module_grid_w", "module_grid_h", "psu_watts")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        w = u.int_in(d.get("width_in"), 12, 600)
        h = u.int_in(d.get("height_in"), 12, 600)
        wind = u.int_in(d.get("wind_psf"), 10, 100)
        dia = u.int_in(d.get("pier_dia_in"), 12, 96)
        depth = u.int_in(d.get("pier_depth_ft"), 1, 20)
        pcount = u.int_in(d.get("pier_count"), 1, 8)
        mwatts = u.int_in(d.get("led_module_watts"), 1, 200)
        gw = u.int_in(d.get("module_grid_w"), 1, 48)
        gh = u.int_in(d.get("module_grid_h"), 1, 48)
        psu = u.int_in(d.get("psu_watts"), 24, 1000)
        if w is None or h is None or wind is None or dia is None or depth is None or pcount is None or mwatts is None or gw is None or gh is None or psu is None:
            return u.inv(tid, "invalid_sign_input")
        wind_lb = u.div_he(wind * w * h, 144)
        cy100 = u.div_he(355 * pcount * dia * dia * depth * 100, 113 * 576 * 27)
        bolts_per = 4 if dia <= 36 else 6
        cols = (w + gw - 1) // gw
        rows = (h + gh - 1) // gh
        mods = cols * rows
        total_w = mods * mwatts
        psu_count = (total_w * 100 + psu * 80 - 1) // (psu * 80)
        load_pct = u.div_he(total_w * 100, psu_count * psu)
        return {"task_id": tid, "status": "valid", "wind_load_lb": wind_lb, "pier_cy_hundredths": cy100, "anchor_bolts_per_pier": bolts_per, "anchor_bolt_total": bolts_per * pcount, "led_module_count": mods, "led_total_watts": total_w, "psu_count": psu_count, "psu_load_pct": load_pct}

    RENDER_FNS = {
        "mfg-masonry-prism-mortar-psi-qa": r_masonry,
        "mfg-medgas-brazing-pressure-test": r_medgas,
        "mfg-megger-ir-ground-fall-test": r_megger,
        "mfg-millwork-field-measure-delta": r_millwork,
        "mfg-monument-sign-footing-led": r_sign,
    }
    return RENDER_FNS


def _init_b3():
    def r_tag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if d.get("shift_date") is None:
            miss.append("shift_date")
        if d.get("shift_start") is None:
            miss.append("shift_start")
        has_csv = d.get("rows_csv") is not None
        if not has_csv and d.get("rows") is None:
            miss.append("rows")
        if miss:
            return u.need(tid, miss)
        if u.parse_date(d.get("shift_date")) is None:
            return u.inv(tid, "bad_value")
        start = u.int_in(d.get("shift_start"), 0, 1439)
        if start is None:
            return u.inv(tid, "bad_value")
        rows = []
        if has_csv:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_value")
            parsed = u.parse_csv(raw, ("signoff", "work", "signed", "sustained", "gust"), 50)
            if parsed is None:
                return u.inv(tid, "bad_value")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) < 5:
                    return u.inv(tid, "bad_value")
                a = u.csv_int(row[0], 0, 1439)
                b = u.csv_int(row[1], 0, 1439)
                c = u.csv_bool(row[2])
                e = u.csv_int(row[3], 0, 200)
                f = u.csv_int(row[4], 0, 400)
                if a is None or b is None or c is None or e is None or f is None:
                    return u.inv(tid, "bad_value")
                rows.append((a, c, e, f))
        else:
            jr = d.get("rows")
            if not isinstance(jr, list) or not jr or len(jr) > 50:
                return u.inv(tid, "bad_value")
            for row in jr:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_value")
                a = u.int_in(row.get("signoff"), 0, 1439)
                b = u.int_in(row.get("work"), 0, 1439)
                c = row.get("signed")
                e = u.int_in(row.get("sustained"), 0, 200)
                f = u.int_in(row.get("gust"), 0, 400)
                if a is None or b is None or not isinstance(c, bool) or e is None or f is None:
                    return u.inv(tid, "bad_value")
                rows.append((a, c, e, f))
        if not rows:
            return u.inv(tid, "bad_value")
        tv = 0
        wv = 0
        for a, c, e, f in rows:
            if a > start or not c:
                tv += 1
            if e > 25 or f > 40:
                wv += 1
        return {"task_id": tid, "status": "valid", "rows": len(rows), "tag_violations": tv, "wind_violations": wv, "stop_work": (tv + wv) > 0}

    def r_bom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("length_ft", "height_ft", "bay_width_ft", "frame_height_in", "plank_ft")
        miss = [k for k in names if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        L = u.int_in(d.get("length_ft"), 1, 1000)
        H = u.int_in(d.get("height_ft"), 1, 1000)
        W = u.int_in(d.get("bay_width_ft"), 1, 100)
        F = u.int_in(d.get("frame_height_in"), 12, 240)
        P = u.int_in(d.get("plank_ft"), 1, 40)
        if L is None or H is None or W is None or F is None or P is None:
            return u.inv(tid, "bad_value")
        lifts = (H * 12 + F - 1) // F
        bays = (L + W - 1) // W
        frames = (bays + 1) * lifts
        braces = bays * lifts
        planks = ((L + P - 1) // P) * 4 * lifts
        toeboard = 2 * L * lifts
        ties = ((L + 29) // 30) * ((H + 25) // 26)
        if ties < 1:
            ties = 1
        return {"task_id": tid, "status": "valid", "lifts": lifts, "frames": frames, "braces": braces, "planks": planks, "toeboard_ft": toeboard, "ties": ties}

    def r_demo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("landfill_tons", "dump_rate_cents_per_ton", "ferrous_lb", "ferrous_cents_per_lb", "copper_lb", "copper_cents_per_lb")
        miss = [k for k in names if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        tons = u.int_in(d.get("landfill_tons"), 1, 100000)
        drate = u.int_in(d.get("dump_rate_cents_per_ton"), 0, 1000000)
        flb = u.int_in(d.get("ferrous_lb"), 0, 1000000)
        frate = u.int_in(d.get("ferrous_cents_per_lb"), 0, 1000000)
        clb = u.int_in(d.get("copper_lb"), 0, 1000000)
        crate = u.int_in(d.get("copper_cents_per_lb"), 0, 1000000)
        if tons is None or drate is None or flb is None or frate is None or clb is None or crate is None:
            return u.inv(tid, "bad_value")
        disposal = tons * drate
        scrap = flb * frate + clb * crate
        return {"task_id": tid, "status": "valid", "disposal_cents": disposal, "scrap_cents": scrap, "net_cents": scrap - disposal}

    def r_tdh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("static_lift_ft", "friction_head_ft", "inflow_gpm", "pump_gpm", "pipe_d_in")
        miss = [k for k in names if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        lift = u.int_in(d.get("static_lift_ft"), 0, 200)
        fric = u.int_in(d.get("friction_head_ft"), 0, 200)
        inflow = u.int_in(d.get("inflow_gpm"), 0, 5000)
        pump = u.int_in(d.get("pump_gpm"), 1, 5000)
        dia = u.int_in(d.get("pipe_d_in"), 1, 36)
        if lift is None or fric is None or inflow is None or pump is None or dia is None:
            return u.inv(tid, "bad_value")
        if pump <= inflow:
            return u.inv(tid, "bad_value")
        vel = u.div_he(4085 * pump, 10000 * dia * dia)
        scour_ok = 4085 * pump >= 21000 * dia * dia
        return {"task_id": tid, "status": "valid", "tdh_ft": lift + fric, "drawdown_gal": (pump - inflow) * 2, "velocity_fps": vel, "scour_ok": scour_ok}

    def r_shot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("length_ft", "height_ft", "thickness_in", "rebound_pct", "sheet_length_ft", "sheet_width_ft")
        miss = [k for k in names if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        L = u.int_in(d.get("length_ft"), 1, 2000)
        H = u.int_in(d.get("height_ft"), 1, 2000)
        T = u.int_in(d.get("thickness_in"), 1, 60)
        R = u.int_in(d.get("rebound_pct"), 0, 100)
        SL = u.int_in(d.get("sheet_length_ft"), 1, 100)
        SW = u.int_in(d.get("sheet_width_ft"), 1, 100)
        if L is None or H is None or T is None or R is None or SL is None or SW is None:
            return u.inv(tid, "bad_value")
        theo = u.div_he(L * H * T, 324)
        num = L * H * T * (100 + R)
        den = 32400
        batched = (num + den - 1) // den
        eff = (SL * 12 - 6) * (SW * 12 - 6)
        sheets = (L * H * 144 + eff - 1) // eff
        return {"task_id": tid, "status": "valid", "theoretical_cy": theo, "batched_cy": batched, "wwf_sheets": sheets, "wwf_order_sf": sheets * SL * SW}

    T1 = "mfg-scaffold-tag-wind-log-audit"

    T2 = "mfg-scaffolding-bay-plank-bom"

    T3 = "mfg-selective-demo-salvage-tie"

    T4 = "mfg-sewage-ejector-pump-tdh-calc"

    T5 = "mfg-shotcrete-gunite-rebound-cy"

    RENDER_FNS = {T1: r_tag, T2: r_bom, T3: r_demo, T4: r_tdh, T5: r_shot}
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
