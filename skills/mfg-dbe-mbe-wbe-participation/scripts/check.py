#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-dbe-mbe-wbe-participation."""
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
    def check_dbe(tid, d, u):
        allowed = ("goal_pct", "commitment_cents", "payments", "payments_csv")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d:
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "bad_input")
        missing = []
        if "goal_pct" not in d or d.get("goal_pct") is None:
            missing.append("goal_pct")
        if "commitment_cents" not in d or d.get("commitment_cents") is None:
            missing.append("commitment_cents")
        if missing:
            return u.need(tid, sorted(missing))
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
                for key in it:
                    if not isinstance(key, str) or key not in ("tier", "amount_cents", "certified"):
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
        total = 0
        for tier, amt, cert in rows:
            if cert:
                if tier == "dealer":
                    total += u.div_he(amt * 60, 100)
                else:
                    total += amt
        pct = u.div_he(total * 100, commitment)
        return {
            "task_id": tid,
            "status": "valid",
            "verified_pct": pct,
            "credited_cents": total,
            "compliant": pct >= goal,
        }

    def check_door(tid, d, u):
        allowed = ("expected_doors", "doors", "doors_csv")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d:
            if not isinstance(key, str) or key not in allowed:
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
                for key in it:
                    if not isinstance(key, str) or key not in keys:
                        return u.inv(tid, "bad_input")
                for key in keys:
                    if key not in it:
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
        bad = 0
        for fr, cl, la, hd, fh in rows:
            if fr in (20, 45, 60, 90) and ((not cl) or (not la) or hd != fh):
                bad += 1
        return {
            "task_id": tid,
            "status": "valid",
            "doors": len(rows),
            "violations": bad,
            "compliant": bad == 0,
        }

    def check_pile(tid, d, u):
        allowed = ("hammer_energy_ftlb", "stroke_in", "set_mils")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d:
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "bad_input")
        missing = [f for f in allowed if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, sorted(missing))
        energy = u.int_in(d.get("hammer_energy_ftlb"), 1, 1000000)
        stroke = u.int_in(d.get("stroke_in"), 1, 240)
        set_mils = u.int_in(d.get("set_mils"), 1, 1000)
        if energy is None or stroke is None or set_mils is None:
            return u.inv(tid, "bad_input")
        enr_den = set_mils + 100
        enr_kips = u.div_he(energy * 2, enr_den)
        blows_ft = u.div_he(12 * 1000, set_mils)
        return {
            "task_id": tid,
            "status": "valid",
            "capacity_kips": enr_kips,
            "blows_per_ft": blows_ft,
        }

    def check_earth(tid, d, u):
        allowed = (
            "length_ft", "cut_start_sf", "cut_end_sf",
            "fill_start_sf", "fill_end_sf", "swell_pct",
            "shrink_pct", "truck_capacity_cy",
        )
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d:
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "bad_input")
        missing = [f for f in allowed if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, sorted(missing))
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
        bcy_cut = u.div_he((cs + ce) * length, 54)
        ccy_fill = u.div_he((fs + fe) * length, 54)
        bcy_fill_req = u.div_he(ccy_fill * 100, 100 - sh)
        if bcy_cut >= bcy_fill_req:
            surplus_bcy = bcy_cut - bcy_fill_req
            exp_lcy = u.div_he(surplus_bcy * (100 + sw), 100)
            imp_lcy = 0
        else:
            deficit_bcy = bcy_fill_req - bcy_cut
            exp_lcy = 0
            imp_lcy = u.div_he(deficit_bcy * (100 + sw), 100)
        total_haul = exp_lcy + imp_lcy
        full_trucks, rem_cy = divmod(total_haul, tc)
        truck_cnt = full_trucks + (1 if rem_cy else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "cut_bank_cy": bcy_cut,
            "fill_bank_cy": ccy_fill,
            "export_cy": exp_lcy,
            "import_cy": imp_lcy,
            "truckloads": truck_cnt,
        }

    def check_elev(tid, d, u):
        req = (
            "spec_width_in", "spec_depth_in", "readings", "pit_depth_in",
            "sump", "ladder", "gfci", "disconnect",
        )
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d:
            if not isinstance(key, str) or key not in req:
                return u.inv(tid, "bad_input")
        missing = [f for f in req if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, sorted(missing))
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
            for key in item:
                if not isinstance(key, str) or key not in ("w", "d"):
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

    CHECK_FNS = {
        "mfg-dbe-mbe-wbe-participation": check_dbe,
        "mfg-door-hardware-schedule-qa": check_door,
        "mfg-driven-pile-blowcount-log": check_pile,
        "mfg-earthwork-cut-fill-swell": check_earth,
        "mfg-elevator-hoistway-plumb-qa": check_elev,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_hvac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("fan_design_cfm", "fan_actual_cfm") if k not in d or d[k] is None]
        if d.get("rows") is None and d.get("rows_csv") is None:
            missing.append("rows")
        if missing:
            return u.need(tid, sorted(missing))
        fan_d = u.int_in(d.get("fan_design_cfm"), 1, 10000000)
        fan_a = u.int_in(d.get("fan_actual_cfm"), 1, 10000000)
        if fan_d is None or fan_a is None:
            return u.inv(tid, "bad_field")
        pairs = []
        if d.get("rows") is not None:
            src = d["rows"]
            if not isinstance(src, list) or len(src) < 1 or len(src) > 50:
                return u.inv(tid, "bad_field")
            for row in src:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_field")
                if u.str_id(row.get("unit"), 80) is None:
                    return u.inv(tid, "bad_field")
                v1 = u.int_in(row.get("design_cfm"), 1, 10000000)
                v2 = u.int_in(row.get("actual_cfm"), 0, 10000000)
                if v1 is None or v2 is None:
                    return u.inv(tid, "bad_field")
                pairs.append((v1, v2))
        else:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            table = u.parse_csv(raw, ("unit", "design_cfm", "actual_cfm"), max_rows=50)
            if not isinstance(table, list) or len(table) < 1 or len(table) > 50:
                return u.inv(tid, "bad_field")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_field")
                if u.str_id(row[0], 80) is None:
                    return u.inv(tid, "bad_field")
                v1 = u.csv_int(row[1], 1, 10000000)
                v2 = u.csv_int(row[2], 0, 10000000)
                if v1 is None or v2 is None:
                    return u.inv(tid, "bad_field")
                pairs.append((v1, v2))
        sum_d = sum(p[0] for p in pairs)
        sum_a = sum(p[1] for p in pairs)
        if sum_a <= 0:
            return u.inv(tid, "bad_field")
        flagged, worst = 0, 0
        for p in pairs:
            dev = u.div_he((p[1] - p[0]) * 10000, p[0])
            mag = abs(dev)
            worst = mag if mag > worst else worst
            flagged += 1 if mag > 1000 else 0
        tot = u.div_he((sum_a - sum_d) * 10000, sum_d)
        fva = u.div_he((fan_a - sum_a) * 10000, sum_a)
        fvd = u.div_he((fan_d - sum_d) * 10000, sum_d)
        ok = flagged == 0 and abs(tot) <= 1000 and abs(fva) <= 1000 and abs(fvd) <= 1000
        return {"task_id": tid, "status": "valid", "units": len(pairs), "design_total_cfm": sum_d,
                "actual_total_cfm": sum_a, "total_dev_bps": tot, "flagged": flagged,
                "max_abs_dev_bps": worst, "fan_vs_actual_bps": fva, "fan_vs_design_bps": fvd, "balanced": ok}

    def fn_check_hx(tid, d, u):
        from decimal import Decimal, localcontext, ROUND_HALF_EVEN
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("hot_gpm", "hot_tin_f", "hot_tout_f", "cold_gpm", "cold_tin_f", "cold_tout_f", "design_ua_btu_hr_f")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        vals = []
        for k, lo, hi in (("hot_gpm", 1, 10000000), ("hot_tin_f", -100, 2000), ("hot_tout_f", -100, 2000),
                          ("cold_gpm", 1, 10000000), ("cold_tin_f", -100, 2000), ("cold_tout_f", -100, 2000),
                          ("design_ua_btu_hr_f", 1, 1000000000000)):
            v = u.int_in(d.get(k), lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals.append(v)
        hg, hi, ho, cg, ci, co, dua = vals
        if hi <= ho or co <= ci:
            return u.inv(tid, "bad_field")
        a = hi - co
        b = ho - ci
        if a <= 0 or b <= 0:
            return u.inv(tid, "bad_field")
        qh = 500 * hg * (hi - ho)
        qc = 500 * cg * (co - ci)
        if qh <= 0 or qc <= 0:
            return u.inv(tid, "bad_field")
        top = qh if qh >= qc else qc
        bal = u.div_he(abs(qh - qc) * 10000, top)
        avg = u.div_he(qh + qc, 2)
        if a == b:
            lm = a * 1000
        else:
            with localcontext() as ctx:
                ctx.prec = 30
                da, db = Decimal(a), Decimal(b)
                lg = ctx.divide(da, db).ln()
                lmt = ctx.divide(da - db, lg)
                lm = int((lmt * 1000).to_integral_value(rounding=ROUND_HALF_EVEN))
        if lm <= 0:
            return u.inv(tid, "bad_field")
        ua = u.div_he(avg * 1000, lm)
        dev = u.div_he((ua - dua) * 10000, dua)
        return {"task_id": tid, "status": "valid", "q_hot_btu_hr": qh, "q_cold_btu_hr": qc,
                "balance_bps": bal, "balance_ok": bal <= 500, "avg_q_btu_hr": avg,
                "lmtd_x1000_f": lm, "ua_actual_btu_hr_f": ua, "design_ua_btu_hr_f": dua,
                "ua_dev_bps": dev, "ua_meets": ua >= dua}

    def fn_check_hydronic(tid, d, u):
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
        if btu is None or dt is None or dia is None or sysg is None or exp is None:
            return u.inv(tid, "bad_field")
        g = u.div_he(btu * 1000, 500 * dt)
        f = u.div_he(g * 817, 2000 * dia * dia)
        a = u.div_he(sysg * exp, 100)
        return {"task_id": tid, "status": "valid", "gpm_milli": g, "fps_milli": f,
                "fps_in_range": 1500 <= f <= 4000, "acceptance_gal_x100": a}

    def fn_check_lighting(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("area_sqft", "allowance_lpd_x100", "fixtures")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        area = u.int_in(d.get("area_sqft"), 1, 10000000)
        allow = u.int_in(d.get("allowance_lpd_x100"), 1, 100000)
        fx = d.get("fixtures")
        if area is None or allow is None or not isinstance(fx, list) or len(fx) < 1 or len(fx) > 50:
            return u.inv(tid, "bad_field")
        watts = 0
        for item in fx:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_field")
            wv = u.int_in(item.get("watts"), 0, 1000000)
            qv = u.int_in(item.get("qty"), 1, 1000000)
            if wv is None or qv is None:
                return u.inv(tid, "bad_field")
            watts += wv * qv
        got = u.div_he(watts * 100, area)
        return {"task_id": tid, "status": "valid", "fixtures": len(fx), "total_watts": watts,
                "area_sqft": area, "realized_lpd_x100": got, "allowance_lpd_x100": allow,
                "compliant": got <= allow}

    def fn_check_pipe(tid, d, u):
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
        recs = []
        if d.get("segments") is not None:
            src = d["segments"]
            if not isinstance(src, list) or len(src) < 1 or len(src) > 50:
                return u.inv(tid, "bad_field")
            for r in src:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_field")
                ips = u.int_in(r.get("ips"), 1, 48)
                tf = u.int_in(r.get("temp_f"), 40, 1000)
                lf = u.int_in(r.get("length_ft"), 1, 1000000)
                fit = u.int_in(r.get("fittings"), 0, 10000)
                if ips is None or tf is None or lf is None or fit is None:
                    return u.inv(tid, "bad_field")
                recs.append((ips, tf, lf, fit))
        else:
            raw = d.get("segments_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            table = u.parse_csv(raw, ("ips", "temp_f", "length_ft", "fittings"), max_rows=50)
            if not isinstance(table, list) or len(table) < 1 or len(table) > 50:
                return u.inv(tid, "bad_field")
            for r in table:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_field")
                ips = u.csv_int(r[0], 1, 48)
                tf = u.csv_int(r[1], 40, 1000)
                lf = u.csv_int(r[2], 1, 1000000)
                fit = u.csv_int(r[3], 0, 10000)
                if ips is None or tf is None or lf is None or fit is None:
                    return u.inv(tid, "bad_field")
                recs.append((ips, tf, lf, fit))
        lf_tot = 0
        e_ft = 0
        f_ft = 0
        jk = 0
        worst = 0
        weighted = 0
        for ips, tf, lf, fit in recs:
            if tf > 250:
                th = 300 if ips <= 2 else 400
                mat = 1
            elif tf > 200:
                th = 250 if ips <= 2 else 300
                mat = 1
            elif tf > 140:
                th = 150 if ips <= 2 else 200
                mat = 0
            elif tf >= 100:
                th = 100 if ips <= 2 else 150
                mat = 0
            else:
                th = 50 if ips <= 2 else 100
                mat = 0
            lf_tot += lf
            if mat:
                f_ft += lf
            else:
                e_ft += lf
            jk += fit
            worst = th if th > worst else worst
            weighted += lf * th
        return {"task_id": tid, "status": "valid", "segments": len(recs), "total_length_ft": lf_tot,
                "elastomeric_ft": e_ft, "fiberglass_ft": f_ft, "fitting_jackets": jk,
                "max_thickness_x100": worst, "thickness_length_x100": weighted}

    CHECK_FNS = {
        "mfg-hvac-tab-air-water-balance": fn_check_hvac,
        "mfg-hx-lmtd-fouling-perf-audit": fn_check_hx,
        "mfg-hydronic-gpm-expansion-tank": fn_check_hydronic,
        "mfg-iecc-lighting-lpd-watt-qa": fn_check_lighting,
        "mfg-iecc-pipe-insulation-takeoff": fn_check_pipe,
    }
    return CHECK_FNS


def _init_b2():
    def c_masonry(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if d.get("f_m_spec_psi") is None:
            missing.append("f_m_spec_psi")
        csv_present = d.get("prisms_csv") is not None
        json_present = d.get("prisms") is not None
        if not csv_present and not json_present:
            missing.append("prisms_csv")
        if missing:
            return u.need(tid, missing)
        f_m = u.int_in(d.get("f_m_spec_psi"), 100, 20000)
        if f_m is None:
            return u.inv(tid, "invalid_masonry_input")
        raw_vals = []
        if csv_present:
            raw = d.get("prisms_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_masonry_input")
            rows = u.parse_csv(raw, ("prism_id", "h_in", "t_in", "load_lb", "area_in2"), max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0:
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
                raw_vals.append((h, t, load, area))
        else:
            prisms = d.get("prisms")
            if not isinstance(prisms, list) or len(prisms) == 0:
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
                raw_vals.append((h, t, load, area))
        out_psi = []
        for h, t, load, area in raw_vals:
            ht = u.div_he(h * 10, t)
            if ht <= 13:
                f = 75
            elif ht <= 15:
                f = 86
            elif ht <= 20:
                f = 100
            elif ht <= 25:
                f = 104
            elif ht <= 30:
                f = 107
            elif ht <= 35:
                f = 110
            elif ht <= 40:
                f = 112
            elif ht <= 45:
                f = 114
            else:
                f = 115
            out_psi.append(u.div_he(load * f, area * 100))
        cnt = len(out_psi)
        s = 0
        for value in out_psi:
            s += value
        avg = u.div_he(s, cnt)
        return {"task_id": tid, "status": "valid", "prism_count": cnt, "avg_psi": avg, "min_psi": min(out_psi), "max_psi": max(out_psi), "pass": avg >= f_m}

    def c_medgas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("start_psi", "end_psi", "start_temp_f", "end_temp_f", "duration_hours", "purge_signed")
        missing = [name for name in fields if d.get(name) is None]
        if missing:
            return u.need(tid, missing)
        sp = u.int_in(d.get("start_psi"), 150, 1000)
        ep = u.int_in(d.get("end_psi"), 0, 1000)
        st = u.int_in(d.get("start_temp_f"), -20, 130)
        et = u.int_in(d.get("end_temp_f"), -20, 130)
        hrs = u.int_in(d.get("duration_hours"), 1, 48)
        signed = d.get("purge_signed")
        if sp is None or ep is None or st is None or et is None or hrs is None or not isinstance(signed, bool):
            return u.inv(tid, "invalid_medgas_input")
        expected = u.div_he((sp * 10 + 147) * (et + 460), st + 460)
        actual = ep * 10 + 147
        drop = expected - actual
        p_ok = drop <= 10
        d_ok = hrs >= 24
        s_ok = signed is True
        return {"task_id": tid, "status": "valid", "corrected_decay_tenths": drop, "pressure_ok": p_ok, "duration_ok": d_ok, "purge_ok": s_ok, "pass": p_ok and d_ok and s_ok}

    def c_megger(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if d.get("min_mohm") is None:
            missing.append("min_mohm")
        if d.get("ground_limit_ohm") is None:
            missing.append("ground_limit_ohm")
        csv_present = d.get("readings_csv") is not None
        json_present = d.get("readings") is not None
        if not csv_present and not json_present:
            missing.append("readings_csv")
        if missing:
            return u.need(tid, missing)
        minimum = u.int_in(d.get("min_mohm"), 1, 100000)
        limit = u.int_in(d.get("ground_limit_ohm"), 1, 25)
        if minimum is None or limit is None:
            return u.inv(tid, "invalid_megger_input")
        raw_vals = []
        if csv_present:
            raw = d.get("readings_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_megger_input")
            rows = u.parse_csv(raw, ("test_id", "insulation_mohm", "temp_c", "ground_ohm"), max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "invalid_megger_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "invalid_megger_input")
                ir = u.csv_int(row[1], 1, 1000000)
                tc = u.csv_int(row[2], 0, 50)
                gr = u.csv_int(row[3], 0, 10000)
                if ir is None or tc is None or gr is None:
                    return u.inv(tid, "invalid_megger_input")
                raw_vals.append((ir, tc, gr))
        else:
            readings = d.get("readings")
            if not isinstance(readings, list) or len(readings) == 0:
                return u.inv(tid, "invalid_megger_input")
            for item in readings:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_megger_input")
                ir = u.int_in(item.get("insulation_mohm"), 1, 1000000)
                tc = u.int_in(item.get("temp_c"), 0, 50)
                gr = u.int_in(item.get("ground_ohm"), 0, 10000)
                if ir is None or tc is None or gr is None:
                    return u.inv(tid, "invalid_megger_input")
                raw_vals.append((ir, tc, gr))
        table = {0: 25, 5: 35, 10: 50, 15: 71, 20: 100, 25: 141, 30: 200, 35: 283, 40: 400, 45: 566, 50: 800}
        min_corrected = None
        max_ground = 0
        for ir, tc, gr in raw_vals:
            bucket = ((tc + 2) // 5) * 5
            if bucket < 0:
                bucket = 0
            if bucket > 50:
                bucket = 50
            corrected = u.div_he(ir * table[bucket], 100)
            if min_corrected is None or corrected < min_corrected:
                min_corrected = corrected
            if gr > max_ground:
                max_ground = gr
        ir_ok = min_corrected >= minimum
        g_ok = max_ground <= limit
        return {"task_id": tid, "status": "valid", "reading_count": len(raw_vals), "min_corrected_mohm": min_corrected, "max_ground_ohm": max_ground, "ir_ok": ir_ok, "ground_ok": g_ok, "pass": ir_ok and g_ok}

    def c_millwork(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("field_width_mm", "shop_width_mm", "field_height_mm", "shop_height_mm", "plumb_deviation_mm", "shim_allowance_mm", "scribe_allowance_mm")
        missing = [name for name in fields if d.get(name) is None]
        if missing:
            return u.need(tid, missing)
        fw = u.int_in(d.get("field_width_mm"), 100, 20000)
        sw = u.int_in(d.get("shop_width_mm"), 100, 20000)
        fh = u.int_in(d.get("field_height_mm"), 100, 20000)
        sh = u.int_in(d.get("shop_height_mm"), 100, 20000)
        pd = u.int_in(d.get("plumb_deviation_mm"), -100, 100)
        sa = u.int_in(d.get("shim_allowance_mm"), 0, 100)
        sc = u.int_in(d.get("scribe_allowance_mm"), 0, 100)
        if fw is None or sw is None or fh is None or sh is None or pd is None or sa is None or sc is None:
            return u.inv(tid, "invalid_millwork_input")
        wd = fw - sw
        hd = fh - sh
        total = sa + sc
        w_ok = abs(wd) <= total
        h_ok = abs(hd) <= total
        p_ok = abs(pd) <= sc
        return {"task_id": tid, "status": "valid", "width_delta_mm": wd, "height_delta_mm": hd, "plumb_delta_mm": pd, "width_ok": w_ok, "height_ok": h_ok, "plumb_ok": p_ok, "pass": w_ok and h_ok and p_ok}

    def c_sign(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("width_in", "height_in", "wind_psf", "pier_dia_in", "pier_depth_ft", "pier_count", "led_module_watts", "module_grid_w", "module_grid_h", "psu_watts")
        missing = [name for name in fields if d.get(name) is None]
        if missing:
            return u.need(tid, missing)
        w = u.int_in(d.get("width_in"), 12, 600)
        h = u.int_in(d.get("height_in"), 12, 600)
        wp = u.int_in(d.get("wind_psf"), 10, 100)
        dia = u.int_in(d.get("pier_dia_in"), 12, 96)
        depth = u.int_in(d.get("pier_depth_ft"), 1, 20)
        pc = u.int_in(d.get("pier_count"), 1, 8)
        mw = u.int_in(d.get("led_module_watts"), 1, 200)
        gw = u.int_in(d.get("module_grid_w"), 1, 48)
        gh = u.int_in(d.get("module_grid_h"), 1, 48)
        psu = u.int_in(d.get("psu_watts"), 24, 1000)
        if w is None or h is None or wp is None or dia is None or depth is None or pc is None or mw is None or gw is None or gh is None or psu is None:
            return u.inv(tid, "invalid_sign_input")
        wind_lb = u.div_he(wp * w * h, 144)
        cy100 = u.div_he(355 * pc * dia * dia * depth * 100, 113 * 576 * 27)
        bpp = 4 if dia <= 36 else 6
        cols = (w + gw - 1) // gw
        rows = (h + gh - 1) // gh
        mods = cols * rows
        watts = mods * mw
        psu_count = (watts * 100 + psu * 80 - 1) // (psu * 80)
        pct = u.div_he(watts * 100, psu_count * psu)
        return {"task_id": tid, "status": "valid", "wind_load_lb": wind_lb, "pier_cy_hundredths": cy100, "anchor_bolts_per_pier": bpp, "anchor_bolt_total": bpp * pc, "led_module_count": mods, "led_total_watts": watts, "psu_count": psu_count, "psu_load_pct": pct}

    CHECK_FNS = {
        "mfg-masonry-prism-mortar-psi-qa": c_masonry,
        "mfg-medgas-brazing-pressure-test": c_medgas,
        "mfg-megger-ir-ground-fall-test": c_megger,
        "mfg-millwork-field-measure-delta": c_millwork,
        "mfg-monument-sign-footing-led": c_sign,
    }
    return CHECK_FNS


def _init_b3():
    def c_tag(tid, d, u):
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
        out = []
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
                signoff = u.csv_int(row[0], 0, 1439)
                work = u.csv_int(row[1], 0, 1439)
                signed = u.csv_bool(row[2])
                sust = u.csv_int(row[3], 0, 200)
                gust = u.csv_int(row[4], 0, 400)
                if signoff is None or work is None or signed is None or sust is None or gust is None:
                    return u.inv(tid, "bad_value")
                out.append((signoff, signed, sust, gust))
        else:
            jr = d.get("rows")
            if not isinstance(jr, list) or not jr or len(jr) > 50:
                return u.inv(tid, "bad_value")
            for item in jr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_value")
                signoff = u.int_in(item.get("signoff"), 0, 1439)
                work = u.int_in(item.get("work"), 0, 1439)
                signed = item.get("signed")
                sust = u.int_in(item.get("sustained"), 0, 200)
                gust = u.int_in(item.get("gust"), 0, 400)
                if signoff is None or work is None or not isinstance(signed, bool) or sust is None or gust is None:
                    return u.inv(tid, "bad_value")
                out.append((signoff, signed, sust, gust))
        if not out:
            return u.inv(tid, "bad_value")
        late = 0
        high = 0
        for signoff, signed, sust, gust in out:
            if (not signed) or signoff > start:
                late += 1
            if sust > 25 or gust > 40:
                high += 1
        return {"task_id": tid, "status": "valid", "rows": len(out), "tag_violations": late, "wind_violations": high, "stop_work": (late + high) > 0}

    def c_bom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("length_ft", "height_ft", "bay_width_ft", "frame_height_in", "plank_ft")
        miss = []
        for k in names:
            if d.get(k) is None:
                miss.append(k)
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

    def c_demo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        bounds = (
            ("landfill_tons", 1, 100000),
            ("dump_rate_cents_per_ton", 0, 1000000),
            ("ferrous_lb", 0, 1000000),
            ("ferrous_cents_per_lb", 0, 1000000),
            ("copper_lb", 0, 1000000),
            ("copper_cents_per_lb", 0, 1000000),
        )
        absent = [key for key, _, _ in bounds if d.get(key) is None]
        if absent:
            return u.need(tid, absent)
        vals = {}
        for key, lo, hi in bounds:
            num = u.int_in(d.get(key), lo, hi)
            if num is None:
                return u.inv(tid, "bad_value")
            vals[key] = num
        dump_cost = vals["landfill_tons"] * vals["dump_rate_cents_per_ton"]
        salvage_rev = (
            vals["ferrous_lb"] * vals["ferrous_cents_per_lb"]
            + vals["copper_lb"] * vals["copper_cents_per_lb"]
        )
        return {
            "task_id": tid,
            "status": "valid",
            "disposal_cents": dump_cost,
            "scrap_cents": salvage_rev,
            "net_cents": salvage_rev - dump_cost,
        }

    def c_tdh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        specs = (
            ("static_lift_ft", 0, 200),
            ("friction_head_ft", 0, 200),
            ("inflow_gpm", 0, 5000),
            ("pump_gpm", 1, 5000),
            ("pipe_d_in", 1, 36),
        )
        absent = [key for key, _, _ in specs if d.get(key) is None]
        if absent:
            return u.need(tid, absent)
        parsed = {}
        for key, lo, hi in specs:
            num = u.int_in(d.get(key), lo, hi)
            if num is None:
                return u.inv(tid, "bad_value")
            parsed[key] = num
        net_gpm = parsed["pump_gpm"] - parsed["inflow_gpm"]
        if net_gpm <= 0:
            return u.inv(tid, "bad_value")
        pipe_d = parsed["pipe_d_in"]
        d_sq = pipe_d ** 2
        vel_fps = u.div_he(4085 * parsed["pump_gpm"], 10000 * d_sq)
        meets_scour = (4085 * parsed["pump_gpm"]) >= (21000 * d_sq)
        return {
            "task_id": tid,
            "status": "valid",
            "tdh_ft": parsed["static_lift_ft"] + parsed["friction_head_ft"],
            "drawdown_gal": net_gpm * 2,
            "velocity_fps": vel_fps,
            "scour_ok": meets_scour,
        }

    def c_shot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        specs = (
            ("length_ft", 1, 2000),
            ("height_ft", 1, 2000),
            ("thickness_in", 1, 60),
            ("rebound_pct", 0, 100),
            ("sheet_length_ft", 1, 100),
            ("sheet_width_ft", 1, 100),
        )
        absent = [key for key, _, _ in specs if d.get(key) is None]
        if absent:
            return u.need(tid, absent)
        v = {}
        for key, lo, hi in specs:
            num = u.int_in(d.get(key), lo, hi)
            if num is None:
                return u.inv(tid, "bad_value")
            v[key] = num
        wall_sf = v["length_ft"] * v["height_ft"]
        cubic_ft_x12 = wall_sf * v["thickness_in"]
        neat_cy = u.div_he(cubic_ft_x12, 324)
        q_cy, r_cy = divmod(cubic_ft_x12 * (100 + v["rebound_pct"]), 32400)
        order_cy = q_cy + (1 if r_cy else 0)
        net_sheet_sqin = (v["sheet_length_ft"] * 12 - 6) * (v["sheet_width_ft"] * 12 - 6)
        q_sh, r_sh = divmod(wall_sf * 144, net_sheet_sqin)
        sheet_cnt = q_sh + (1 if r_sh else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "theoretical_cy": neat_cy,
            "batched_cy": order_cy,
            "wwf_sheets": sheet_cnt,
            "wwf_order_sf": sheet_cnt * v["sheet_length_ft"] * v["sheet_width_ft"],
        }

    T1 = "mfg-scaffold-tag-wind-log-audit"

    T2 = "mfg-scaffolding-bay-plank-bom"

    T3 = "mfg-selective-demo-salvage-tie"

    T4 = "mfg-sewage-ejector-pump-tdh-calc"

    T5 = "mfg-shotcrete-gunite-rebound-cy"

    CHECK_FNS = {T1: c_tag, T2: c_bom, T3: c_demo, T4: c_tdh, T5: c_shot}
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
