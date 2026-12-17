#!/usr/bin/env python3
"""Deterministic renderer for kicad-bom-mouser-csv."""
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
  "kicad-bom-mouser-csv": "kicad-bom-mouser-csv",
  "laser-cut-kerf-table": "laser-cut-kerf-table",
  "ops-maker-3dprint-plate-pack-xy": "ops-maker-3dprint-plate-pack-xy",
  "ops-maker-555-timer-rc-values": "ops-maker-555-timer-rc-values",
  "ops-maker-acoustic-room-modes": "ops-maker-acoustic-room-modes",
  "ops-maker-antenna-dipole-length": "ops-maker-antenna-dipole-length",
  "ops-maker-aquascape-hardscape-wt": "ops-maker-aquascape-hardscape-wt",
  "ops-maker-battery-series-parallel": "ops-maker-battery-series-parallel",
  "ops-maker-belt-pulley-steps-mm": "ops-maker-belt-pulley-steps-mm",
  "ops-maker-cnc-chipload-rpm-calc": "ops-maker-cnc-chipload-rpm-calc",
  "ops-maker-ffmpeg-gif-palette-cmd": "ops-maker-ffmpeg-gif-palette-cmd",
  "ops-maker-font-woff2-subset-plan": "ops-maker-font-woff2-subset-plan",
  "ops-maker-gcode-filament-cost": "ops-maker-gcode-filament-cost",
  "ops-maker-gcode-z-layer-audit": "ops-maker-gcode-z-layer-audit",
  "ops-maker-kicad-gerber-drill-qa": "ops-maker-kicad-gerber-drill-qa",
  "ops-maker-klipper-printer-cfg-qa": "ops-maker-klipper-printer-cfg-qa",
  "ops-maker-laser-bed-nest-waste": "ops-maker-laser-bed-nest-waste",
  "ops-maker-leadscrew-z-magic-num": "ops-maker-leadscrew-z-magic-num",
  "ops-maker-led-series-resistor": "ops-maker-led-series-resistor",
  "ops-maker-midi-cc-map-conflict": "ops-maker-midi-cc-map-conflict"
}
REQ_FIELDS = {
  "kicad-bom-mouser-csv": [
    "rows"
  ],
  "laser-cut-kerf-table": [
    "material",
    "thickness_um",
    "kerf_um",
    "panel_area_cm2",
    "sheet_area_cm2",
    "panel_count"
  ],
  "ops-maker-3dprint-plate-pack-xy": [
    "parts",
    "bed_w_mm",
    "bed_d_mm",
    "skirt_mm"
  ],
  "ops-maker-555-timer-rc-values": [
    "target_hz",
    "duty_pct",
    "tolerance_pct"
  ],
  "ops-maker-acoustic-room-modes": [
    "length_cm",
    "width_cm",
    "height_cm",
    "rt60_ms"
  ],
  "ops-maker-antenna-dipole-length": [
    "freq_mhz",
    "vf_pct"
  ],
  "ops-maker-aquascape-hardscape-wt": [
    "length_cm",
    "width_cm",
    "front_cm",
    "back_cm"
  ],
  "ops-maker-battery-series-parallel": [
    "s",
    "p",
    "v_nom_mv",
    "v_full_mv",
    "v_cut_mv",
    "cap_mah",
    "max_ma",
    "mass_g"
  ],
  "ops-maker-belt-pulley-steps-mm": [
    "step_deg_x100",
    "microstep",
    "pitch_mm_x100",
    "pulley_teeth"
  ],
  "ops-maker-cnc-chipload-rpm-calc": [
    "sfm",
    "dia_mm_x100",
    "flutes",
    "chipload_mm_x1000",
    "doc_mm_x100",
    "min_rpm",
    "max_rpm"
  ],
  "ops-maker-ffmpeg-gif-palette-cmd": [
    "width",
    "height",
    "fps",
    "duration_ms"
  ],
  "ops-maker-font-woff2-subset-plan": [
    "text",
    "cmap"
  ],
  "ops-maker-gcode-filament-cost": [
    "e_mm",
    "d_um",
    "density_mg_cm3",
    "price_cents_per_kg"
  ],
  "ops-maker-gcode-z-layer-audit": [
    "z_um",
    "feed_mm_min",
    "max_gap_um",
    "retract_um",
    "max_retract_um",
    "fan_percent",
    "bridging"
  ],
  "ops-maker-kicad-gerber-drill-qa": [
    "files",
    "copper_layers",
    "unit"
  ],
  "ops-maker-klipper-printer-cfg-qa": [
    "pins",
    "heaters",
    "steppers"
  ],
  "ops-maker-laser-bed-nest-waste": [
    "sheet_w",
    "sheet_h",
    "kerf",
    "parts"
  ],
  "ops-maker-leadscrew-z-magic-num": [
    "pitch_um",
    "starts",
    "steps_per_rev",
    "nozzle_um"
  ],
  "ops-maker-led-series-resistor": [
    "vcc_mv",
    "vf_mv",
    "count",
    "target_ma",
    "rating_mw"
  ],
  "ops-maker-midi-cc-map-conflict": [
    "messages"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "kicad-bom-mouser-csv": [
    "bom_csv",
    "rows"
  ],
  "laser-cut-kerf-table": [
    "kerf_um",
    "material",
    "panel_area_cm2",
    "panel_count",
    "sheet_area_cm2",
    "thickness_um"
  ],
  "ops-maker-3dprint-plate-pack-xy": [
    "bed_d_mm",
    "bed_w_mm",
    "parts",
    "skirt_mm"
  ],
  "ops-maker-555-timer-rc-values": [
    "duty_pct",
    "target_hz",
    "tolerance_pct"
  ],
  "ops-maker-acoustic-room-modes": [
    "height_cm",
    "length_cm",
    "max_hz",
    "rt60_ms",
    "width_cm"
  ],
  "ops-maker-antenna-dipole-length": [
    "freq_mhz",
    "vf_pct"
  ],
  "ops-maker-aquascape-hardscape-wt": [
    "back_cm",
    "front_cm",
    "length_cm",
    "width_cm"
  ],
  "ops-maker-battery-series-parallel": [
    "cap_mah",
    "mass_g",
    "max_ma",
    "p",
    "s",
    "v_cut_mv",
    "v_full_mv",
    "v_nom_mv"
  ],
  "ops-maker-belt-pulley-steps-mm": [
    "microstep",
    "pitch_mm_x100",
    "pulley_teeth",
    "step_deg_x100"
  ],
  "ops-maker-cnc-chipload-rpm-calc": [
    "chipload_mm_x1000",
    "dia_mm_x100",
    "doc_mm_x100",
    "flutes",
    "max_rpm",
    "min_rpm",
    "sfm"
  ],
  "ops-maker-ffmpeg-gif-palette-cmd": [
    "duration_ms",
    "fps",
    "height",
    "max_width",
    "width"
  ],
  "ops-maker-font-woff2-subset-plan": [
    "cmap",
    "text"
  ],
  "ops-maker-gcode-filament-cost": [
    "d_um",
    "density_mg_cm3",
    "e_mm",
    "price_cents_per_kg"
  ],
  "ops-maker-gcode-z-layer-audit": [
    "bridging",
    "fan_percent",
    "feed_mm_min",
    "max_gap_um",
    "max_retract_um",
    "retract_um",
    "z_um"
  ],
  "ops-maker-kicad-gerber-drill-qa": [
    "copper_layers",
    "files",
    "unit"
  ],
  "ops-maker-klipper-printer-cfg-qa": [
    "heaters",
    "pins",
    "steppers"
  ],
  "ops-maker-laser-bed-nest-waste": [
    "kerf",
    "parts",
    "sheet_h",
    "sheet_w"
  ],
  "ops-maker-leadscrew-z-magic-num": [
    "nozzle_um",
    "pitch_um",
    "starts",
    "steps_per_rev"
  ],
  "ops-maker-led-series-resistor": [
    "count",
    "rating_mw",
    "target_ma",
    "vcc_mv",
    "vf_mv"
  ],
  "ops-maker-midi-cc-map-conflict": [
    "messages"
  ]
}.items()}
CSV_MODES = {
  "kicad-bom-mouser-csv": [
    "rows",
    "bom_csv"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_kicad(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        parsed = []
        if "rows" in d and d.get("rows") is not None:
            rows = d.get("rows")
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_value")
            for it in rows:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_value")
                m, f, ds = it.get("mpn"), it.get("footprint"), it.get("designators")
                if not isinstance(m, str) or not isinstance(f, str) or not isinstance(ds, str):
                    return u.inv(tid, "bad_value")
                m, f = m.strip(), f.strip()
                cnt = len([x for x in ds.replace(";", ",").replace("|", ",").split(",") if x.strip()])
                if not m or cnt == 0:
                    return u.inv(tid, "bad_value")
                parsed.append((m, f, cnt))
        elif "bom_csv" in d and d.get("bom_csv") is not None:
            raw = d.get("bom_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_value")
            rows = u.parse_csv(raw, ("designators", "mpn", "footprint"))
            if not rows:
                return u.inv(tid, "bad_value")
            for row in rows:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_value")
                ds, m, f = row[0], row[1], row[2]
                if not isinstance(ds, str) or not isinstance(m, str) or not isinstance(f, str):
                    return u.inv(tid, "bad_value")
                m, f = m.strip(), f.strip()
                cnt = len([x for x in ds.replace(";", ",").replace("|", ",").split(",") if x.strip()])
                if not m or cnt == 0:
                    return u.inv(tid, "bad_value")
                parsed.append((m, f, cnt))
        else:
            return u.need(tid, ["rows"])
        groups = {}
        for m, f, cnt in parsed:
            k = (m, f)
            groups[k] = groups.get(k, 0) + cnt
        out, total = [], 0
        for m, f in sorted(groups):
            q = groups[(m, f)]
            total += q
            out.append({"mpn": m, "footprint": f, "qty": q})
        return {"task_id": tid, "status": "valid", "groups": out, "total_qty": total}

    def fn_render_kerf(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("material", "thickness_um", "kerf_um", "panel_area_cm2", "sheet_area_cm2", "panel_count")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        mat = u.str_id(d.get("material"))
        if mat not in ("plywood", "acrylic"):
            return u.inv(tid, "bad_value")
        th = u.int_in(d.get("thickness_um"), 1, 1000000)
        kf = u.int_in(d.get("kerf_um"), 0, 1000000)
        pa = u.int_in(d.get("panel_area_cm2"), 1, 1000000000)
        sa = u.int_in(d.get("sheet_area_cm2"), 1, 1000000000)
        pc = u.int_in(d.get("panel_count"), 1, 100000)
        if th is None or kf is None or pa is None or sa is None or pc is None:
            return u.inv(tid, "bad_value")
        if kf >= th or pa * pc > sa:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "material": mat, "tab_width_um": th + kf, "slot_width_um": th - kf, "sheet_utilization_pct_x100": u.div_he(pa * pc * 10000, sa)}

    def fn_render_plate(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("parts", "bed_w_mm", "bed_d_mm", "skirt_mm")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        bw = u.int_in(d.get("bed_w_mm"), 1, 1000000)
        bd = u.int_in(d.get("bed_d_mm"), 1, 1000000)
        sk = u.int_in(d.get("skirt_mm"), 0, 1000000)
        if bw is None or bd is None or sk is None:
            return u.inv(tid, "bad_value")
        raw = d.get("parts")
        if not isinstance(raw, list) or len(raw) == 0:
            return u.inv(tid, "bad_value")
        seen, parts = set(), []
        for it in raw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_value")
            pid = u.str_id(it.get("id"))
            w = u.int_in(it.get("w_mm"), 1, 1000000)
            dp = u.int_in(it.get("d_mm"), 1, 1000000)
            if pid is None or w is None or dp is None or pid in seen:
                return u.inv(tid, "bad_value")
            seen.add(pid)
            W, D = w + sk, dp + sk
            if W > bw or D > bd:
                return u.inv(tid, "bad_value")
            parts.append((pid, W, D))
        parts.sort(key=lambda t: (-t[2], -t[1], t[0]))
        plates = []
        for pid, W, D in parts:
            placed = False
            for pl in plates:
                for sh in pl["shelves"]:
                    if sh[1] >= D and sh[2] + W <= bw:
                        pl["placements"].append({"id": pid, "x_mm": sh[2], "y_mm": sh[0]})
                        sh[2] += W
                        placed = True
                        break
                if placed:
                    break
                if pl["used_y"] + D <= bd:
                    pl["shelves"].append([pl["used_y"], D, W])
                    pl["placements"].append({"id": pid, "x_mm": 0, "y_mm": pl["used_y"]})
                    pl["used_y"] += D
                    placed = True
                    break
            if not placed:
                plates.append({"shelves": [[0, D, W]], "used_y": D, "placements": [{"id": pid, "x_mm": 0, "y_mm": 0}]})
        out = [{"placements": pl["placements"]} for pl in plates]
        return {"task_id": tid, "status": "valid", "plates": out, "plate_count": len(out)}

    def fn_render_timer(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("target_hz", "duty_pct", "tolerance_pct")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        target = u.int_in(d.get("target_hz"), 1, 5000000)
        duty = u.int_in(d.get("duty_pct"), 1, 100)
        tol = u.int_in(d.get("tolerance_pct"), 0, 50)
        if target is None or duty is None or tol is None:
            return u.inv(tid, "bad_value")
        bases = (100, 110, 120, 130, 150, 160, 180, 200, 220, 240, 270, 300, 330, 360, 390, 430, 470, 510, 560, 620, 680, 750, 820, 910)
        rvals = []
        for dec in range(1, 5):
            for b in bases:
                rvals.append(b * (10 ** dec))
        caps = (1000, 2200, 4700, 10000, 22000, 47000, 100000, 220000, 470000, 1000000)
        f_num, tol_x, duty_x = 1440000000000, tol * 100, duty * 100
        best, best_key = None, None
        for r1 in rvals:
            for r2 in rvals:
                s = r1 + 2 * r2
                dval = u.div_he((r1 + r2) * 10000, s)
                derr = abs(dval - duty_x)
                if derr > tol_x:
                    continue
                for c in caps:
                    den = s * c
                    diff = abs(f_num - target * den)
                    ferr = u.div_he(diff * 10000, target * den)
                    if ferr > tol_x:
                        continue
                    key = (ferr, derr, r1, r2, c)
                    if best_key is None or key < best_key:
                        best_key, best = key, (r1, r2, c, den, dval, ferr, derr)
        if best is None:
            return u.inv(tid, "bad_value")
        r1, r2, c, den, dval, ferr, derr = best
        return {"task_id": tid, "status": "valid", "r1_ohm": r1, "r2_ohm": r2, "c_pf": c, "freq_hz_x100": u.div_he(f_num * 100, den), "duty_pct_x100": dval, "freq_error_pct_x100": ferr, "duty_error_pct_x100": derr}

    def fn_render_room(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("length_cm", "width_cm", "height_cm", "rt60_ms")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        L = u.int_in(d.get("length_cm"), 100, 10000)
        W = u.int_in(d.get("width_cm"), 100, 10000)
        H = u.int_in(d.get("height_cm"), 100, 10000)
        rt = u.int_in(d.get("rt60_ms"), 50, 60000)
        if "max_hz" in d and d.get("max_hz") is not None:
            mx = u.int_in(d.get("max_hz"), 20, 500)
        else:
            mx = 300
        if L is None or W is None or H is None or rt is None or mx is None:
            return u.inv(tid, "bad_value")
        import math
        L2, W2, H2 = L * L, W * W, H * H
        B = L2 * W2 * H2
        limx = (2 * mx * L) // 34300
        limy = (2 * mx * W) // 34300
        limz = (2 * mx * H) // 34300
        if (limx + 1) * (limy + 1) * (limz + 1) > 50000:
            return u.inv(tid, "bad_value")
        modes = []
        for nx in range(limx + 1):
            for ny in range(limy + 1):
                for nz in range(limz + 1):
                    count = (nx > 0) + (ny > 0) + (nz > 0)
                    if count == 0:
                        continue
                    A = nx * nx * W2 * H2 + ny * ny * L2 * H2 + nz * nz * L2 * W2
                    hz100 = math.isqrt((1715000 * 1715000 * A) // B)
                    if hz100 > mx * 100:
                        continue
                    kind = "axial" if count == 1 else ("tangential" if count == 2 else "oblique")
                    modes.append((hz100, nx, ny, nz, kind))
                    if len(modes) > 2000:
                        return u.inv(tid, "bad_value")
        modes.sort()
        clusters, i, n = [], 0, len(modes)
        while i < n:
            hz = modes[i][0]
            j = i + 1
            while j < n and modes[j][0] == hz:
                j += 1
            if j - i > 1:
                clusters.append({"hz_x100": hz, "count": j - i})
            i = j
        out = [{"nx": nx, "ny": ny, "nz": nz, "hz_x100": hz, "kind": kind} for hz, nx, ny, nz, kind in modes]
        wh = u.div_he(W * 100, H)
        lw = u.div_he(L * 100, W)
        fit = (wh >= 120 and wh <= 180 and lw >= 130 and lw <= 200)
        return {"task_id": tid, "status": "valid", "mode_count": len(out), "modes": out, "coincident_clusters": clusters, "bolt_fit": fit, "bolt_wh_ratio_x100": wh, "bolt_lw_ratio_x100": lw}

    RENDER_FNS = {
        "kicad-bom-mouser-csv": fn_render_kicad,
        "laser-cut-kerf-table": fn_render_kerf,
        "ops-maker-3dprint-plate-pack-xy": fn_render_plate,
        "ops-maker-555-timer-rc-values": fn_render_timer,
        "ops-maker-acoustic-room-modes": fn_render_room,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_antenna(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("freq_mhz", "vf_pct")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        f = u.int_in(d.get("freq_mhz"), 1, 100000)
        vf = u.int_in(d.get("vf_pct"), 1, 100)
        if f is None or vf is None:
            return u.inv(tid, "bad_int")
        c_mm = 299792458000
        total_mm = u.div_he(c_mm * vf, f * 200000000)
        leg_mm = u.div_he(c_mm * vf, f * 400000000)
        radial_mm = u.div_he(c_mm * vf, f * 400000000)
        total_ft = u.div_he(total_mm * 1250, 381)
        leg_ft = u.div_he(leg_mm * 1250, 381)
        radial_ft = u.div_he(radial_mm * 1250, 381)
        return {
            "task_id": tid,
            "status": "valid",
            "freq_mhz": f,
            "vf_pct": vf,
            "total_length_mm": total_mm,
            "leg_length_mm": leg_mm,
            "radial_length_mm": radial_mm,
            "radials": 4,
            "total_radial_wire_mm": radial_mm * 4,
            "total_length_ft_milli": total_ft,
            "leg_length_ft_milli": leg_ft,
            "radial_length_ft_milli": radial_ft,
        }

    def fn_render_aquascape(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("length_cm", "width_cm", "front_cm", "back_cm")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        length = u.int_in(d.get("length_cm"), 10, 500)
        width = u.int_in(d.get("width_cm"), 10, 500)
        front = u.int_in(d.get("front_cm"), 1, 200)
        back = u.int_in(d.get("back_cm"), 1, 200)
        if length is None or width is None or front is None or back is None:
            return u.inv(tid, "bad_int")
        volume_ml = u.div_he(length * width * (front + back), 2)
        bags_3l = (volume_ml + 2999) // 3000
        bags_9l = (volume_ml + 8999) // 9000
        return {
            "task_id": tid,
            "status": "valid",
            "length_cm": length,
            "width_cm": width,
            "front_cm": front,
            "back_cm": back,
            "volume_ml": volume_ml,
            "volume_l_x100": u.div_he(volume_ml, 10),
            "bags_3l": bags_3l,
            "bags_9l": bags_9l,
        }

    def fn_render_battery(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("s", "p", "v_nom_mv", "v_full_mv", "v_cut_mv", "cap_mah", "max_ma", "mass_g")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        s = u.int_in(d.get("s"), 1, 100)
        p = u.int_in(d.get("p"), 1, 100)
        v_nom = u.int_in(d.get("v_nom_mv"), 500, 5000)
        v_full = u.int_in(d.get("v_full_mv"), 500, 5000)
        v_cut = u.int_in(d.get("v_cut_mv"), 500, 5000)
        cap = u.int_in(d.get("cap_mah"), 50, 200000)
        max_ma = u.int_in(d.get("max_ma"), 50, 200000)
        mass = u.int_in(d.get("mass_g"), 1, 2000)
        if s is None or p is None or v_nom is None or v_full is None or v_cut is None or cap is None or max_ma is None or mass is None:
            return u.inv(tid, "bad_int")
        pack_nom = s * v_nom
        pack_cap = p * cap
        pack_max_ma = p * max_ma
        return {
            "task_id": tid,
            "status": "valid",
            "pack_nominal_mv": pack_nom,
            "pack_full_mv": s * v_full,
            "pack_cutoff_mv": s * v_cut,
            "pack_capacity_mah": pack_cap,
            "pack_wh_mwh": u.div_he(pack_nom * pack_cap, 1000),
            "pack_wh_round": u.div_he(pack_nom * pack_cap, 1000000),
            "pack_mass_g": s * p * mass,
            "pack_max_ma": pack_max_ma,
            "required_rating_a": (pack_max_ma + 999) // 1000,
        }

    def fn_render_belt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("step_deg_x100", "microstep", "pitch_mm_x100", "pulley_teeth")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        deg = u.int_in(d.get("step_deg_x100"), 1, 36000)
        micro = u.int_in(d.get("microstep"), 1, 256)
        pitch = u.int_in(d.get("pitch_mm_x100"), 10, 10000)
        teeth = u.int_in(d.get("pulley_teeth"), 1, 500)
        if deg is None or micro is None or pitch is None or teeth is None:
            return u.inv(tid, "bad_int")
        return {
            "task_id": tid,
            "status": "valid",
            "steps_per_mm_x1000": u.div_he(3600000 * micro * 1000, deg * pitch * teeth),
            "rotation_distance_mm_x100": pitch * teeth,
            "microsteps_per_rev": u.div_he(36000 * micro, deg),
        }

    def fn_render_cnc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("sfm", "dia_mm_x100", "flutes", "chipload_mm_x1000", "doc_mm_x100", "min_rpm", "max_rpm")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        sfm = u.int_in(d.get("sfm"), 10, 5000)
        dia = u.int_in(d.get("dia_mm_x100"), 50, 10000)
        flutes = u.int_in(d.get("flutes"), 1, 12)
        chips = u.int_in(d.get("chipload_mm_x1000"), 1, 1000)
        doc = u.int_in(d.get("doc_mm_x100"), 1, 10000)
        lo = u.int_in(d.get("min_rpm"), 1000, 30000)
        hi = u.int_in(d.get("max_rpm"), 1000, 60000)
        if sfm is None or dia is None or flutes is None or chips is None or doc is None or lo is None or hi is None:
            return u.inv(tid, "bad_int")
        if lo > hi:
            return u.inv(tid, "bad_range")
        raw = u.div_he(sfm * 3048 * 113 * 10, 355 * dia)
        rpm = raw
        clamped = 0
        if rpm < lo:
            rpm = lo
            clamped = 1
        elif rpm > hi:
            rpm = hi
            clamped = 1
        feed = u.div_he(rpm * flutes * chips, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "rpm_raw": raw,
            "rpm": rpm,
            "clamped": clamped,
            "feed_mm_per_min": feed,
            "mrr_cm3_min_x1000": u.div_he(feed * dia * doc, 10000),
            "mrr_cm3_min_x1": u.div_he(feed * dia * doc, 10000000),
        }

    RENDER_FNS = {
        "ops-maker-antenna-dipole-length": fn_render_antenna,
        "ops-maker-aquascape-hardscape-wt": fn_render_aquascape,
        "ops-maker-battery-series-parallel": fn_render_battery,
        "ops-maker-belt-pulley-steps-mm": fn_render_belt,
        "ops-maker-cnc-chipload-rpm-calc": fn_render_cnc,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_ffmpeg_gif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("width", "height", "fps", "duration_ms")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        allowed = {"width", "height", "fps", "duration_ms", "max_width"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_field")
        w = u.int_in(d["width"], 1, 8192)
        if w is None:
            return u.inv(tid, "bad_width")
        h = u.int_in(d["height"], 1, 8192)
        if h is None:
            return u.inv(tid, "bad_height")
        fps = u.int_in(d["fps"], 1, 240)
        if fps is None:
            return u.inv(tid, "bad_fps")
        dur = u.int_in(d["duration_ms"], 1, 600000)
        if dur is None:
            return u.inv(tid, "bad_duration")
        mw = 1280
        if "max_width" in d and d["max_width"] is not None:
            mw = u.int_in(d["max_width"], 1, 8192)
            if mw is None:
                return u.inv(tid, "bad_max_width")
        cap = w if w <= mw else mw
        out_h = u.div_he(h * cap, w)
        if out_h < 1:
            out_h = 1
        fps_out = fps if fps <= 60 else 60
        sec = "%d.%03d" % (dur // 1000, dur % 1000)
        fc = ("[0:v]fps=%d,scale=%d:%d:flags=lanczos,split[a][b];"
              "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer" % (fps_out, cap, out_h))
        return {
            "task_id": tid, "status": "valid", "width": cap, "height": out_h,
            "fps": fps_out, "duration_ms": dur,
            "argv": ["ffmpeg", "-y", "-hide_banner", "-i", "input", "-t", sec,
                     "-filter_complex", fc, "-loop", "0", "out.gif"],
        }

    def fn_render_font_subset(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("text", "cmap")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        allowed = {"text", "cmap"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_field")
        text = d["text"]
        if not isinstance(text, str) or len(text) < 1 or len(text) > 1000:
            return u.inv(tid, "bad_text")
        cmap = d["cmap"]
        if not isinstance(cmap, list) or len(cmap) < 1 or len(cmap) > 4096:
            return u.inv(tid, "bad_cmap")
        seen = set()
        for x in cmap:
            if type(x) is not int or x < 0 or x > 1114111:
                return u.inv(tid, "bad_cmap")
            seen.add(x)
        cps = sorted(set(ord(ch) for ch in text))
        missing = [cp for cp in cps if cp not in seen]
        parts = []
        i = 0
        n = len(cps)
        while i < n:
            j = i
            while j + 1 < n and cps[j + 1] == cps[j] + 1:
                j += 1
            if i == j:
                parts.append("U+%X" % cps[i])
            else:
                parts.append("U+%X-%X" % (cps[i], cps[j]))
            i = j + 1
        css = "unicode-range: " + ",".join(parts) + ";"
        return {"task_id": tid, "status": "valid", "codepoints": cps,
                "missing": missing, "glyph_ok": len(missing) == 0,
                "css_unicode_range": css}

    def fn_render_filament_cost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("e_mm", "d_um", "density_mg_cm3", "price_cents_per_kg")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        allowed = {"e_mm", "d_um", "density_mg_cm3", "price_cents_per_kg"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_field")
        e_mm = u.int_in(d["e_mm"], 0, 1000000)
        if e_mm is None:
            return u.inv(tid, "bad_extrusion")
        d_um = u.int_in(d["d_um"], 100, 5000)
        if d_um is None:
            return u.inv(tid, "bad_diameter")
        dens = u.int_in(d["density_mg_cm3"], 100, 30000)
        if dens is None:
            return u.inv(tid, "bad_density")
        price = u.int_in(d["price_cents_per_kg"], 0, 1000000)
        if price is None:
            return u.inv(tid, "bad_price")
        base = 355 * d_um * d_um * dens
        mass_mg = u.div_he(e_mm * base, 113 * 4000000000)
        cost_cents = u.div_he(e_mm * base * price, 113 * 4000000000000000)
        return {"task_id": tid, "status": "valid", "extrusion_mm": e_mm,
                "mass_mg": mass_mg, "cost_cents": cost_cents}

    def fn_render_z_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("z_um", "feed_mm_min", "max_gap_um", "retract_um", "max_retract_um", "fan_percent", "bridging")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        allowed = set(req)
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_field")
        zr = d["z_um"]
        if not isinstance(zr, list) or len(zr) < 1 or len(zr) > 1000:
            return u.inv(tid, "bad_z")
        zs = []
        for x in zr:
            if type(x) is not int or x < 1 or x > 1000000:
                return u.inv(tid, "bad_z")
            zs.append(x)
        fr = d["feed_mm_min"]
        if not isinstance(fr, list) or len(fr) < 1 or len(fr) > 1000:
            return u.inv(tid, "bad_feed")
        feeds = []
        for x in fr:
            if type(x) is not int or x < 1 or x > 1000000:
                return u.inv(tid, "bad_feed")
            feeds.append(x)
        max_gap = u.int_in(d["max_gap_um"], 1, 1000000)
        if max_gap is None:
            return u.inv(tid, "bad_max_gap")
        retract = u.int_in(d["retract_um"], 0, 1000000)
        if retract is None:
            return u.inv(tid, "bad_retract")
        max_retract = u.int_in(d["max_retract_um"], 0, 1000000)
        if max_retract is None:
            return u.inv(tid, "bad_max_retract")
        fan = u.int_in(d["fan_percent"], 0, 100)
        if fan is None:
            return u.inv(tid, "bad_fan")
        bridge = d["bridging"]
        if type(bridge) is not bool:
            return u.inv(tid, "bad_bridging")
        nonmono = False
        gap = False
        for i in range(1, len(zs)):
            if zs[i] < zs[i - 1]:
                nonmono = True
            if zs[i] - zs[i - 1] > max_gap:
                gap = True
        too_much = retract > max_retract
        zero_fan = bridge and fan == 0
        return {"task_id": tid, "status": "valid", "layers": len(zs),
                "z_nonmonotonic": nonmono, "z_gap": gap,
                "max_feed_mm_min": max(feeds),
                "excessive_retract": too_much, "zero_fan_bridge": zero_fan,
                "ok": not (nonmono or gap or too_much or zero_fan)}

    def fn_render_gerber_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("files", "copper_layers", "unit")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        allowed = {"files", "copper_layers", "unit"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_field")
        files = d["files"]
        if not isinstance(files, list) or len(files) < 1 or len(files) > 256:
            return u.inv(tid, "bad_files")
        for f in files:
            if not isinstance(f, str) or len(f) < 1 or len(f) > 80:
                return u.inv(tid, "bad_files")
        layers = u.int_in(d["copper_layers"], 2, 32)
        if layers is None:
            return u.inv(tid, "bad_layers")
        unit = d["unit"]
        if not isinstance(unit, str) or (unit != "mm" and unit != "in"):
            return u.inv(tid, "bad_unit")
        names = set(files)
        needed = ["F.Cu", "B.Cu", "Edge.Cuts", "F.Mask", "B.Mask", "F.SilkS", "B.SilkS"]
        for i in range(1, layers - 1):
            needed.append("In%d.Cu" % i)
        missing = sorted(n for n in needed if n not in names)
        has_drill = False
        for n in names:
            low = n.lower()
            if low.endswith(".drl") or low.endswith(".xln"):
                has_drill = True
                break
        unit_ok = unit == "mm"
        return {"task_id": tid, "status": "valid", "copper_layers": layers,
                "missing_layers": missing, "missing_drill": not has_drill,
                "unit_ok": unit_ok, "qa_ok": (not missing) and has_drill and unit_ok}

    RENDER_FNS = {
        "ops-maker-ffmpeg-gif-palette-cmd": fn_render_ffmpeg_gif,
        "ops-maker-font-woff2-subset-plan": fn_render_font_subset,
        "ops-maker-gcode-filament-cost": fn_render_filament_cost,
        "ops-maker-gcode-z-layer-audit": fn_render_z_audit,
        "ops-maker-kicad-gerber-drill-qa": fn_render_gerber_qa,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_klipper(tid, d, u):
        req = ("pins", "heaters", "steppers")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        pins, heaters, steppers = d.get("pins"), d.get("heaters"), d.get("steppers")
        if not isinstance(pins, list) or not isinstance(heaters, list) or not isinstance(steppers, list):
            return u.inv(tid, "bad_input")
        seen = set()
        for it in pins:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            p, s = u.str_id(it.get("pin")), u.str_id(it.get("section"))
            if p is None or s is None:
                return u.inv(tid, "bad_input")
            if p in seen:
                return u.inv(tid, "duplicate_pin")
            seen.add(p)
        for it in heaters:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            mt = u.int_in(it.get("max_temp"), 1, 1000)
            ceil = u.int_in(it.get("ceiling"), 1, 1000)
            if mt is None or ceil is None:
                return u.inv(tid, "bad_input")
            if mt > ceil:
                return u.inv(tid, "temp_over_ceiling")
        for it in steppers:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            lo = u.int_in(it.get("min"), -100000, 100000)
            hi = u.int_in(it.get("max"), -100000, 100000)
            if lo is None or hi is None or lo > hi:
                return u.inv(tid, "bad_stepper")
        return {"task_id": tid, "status": "valid", "pin_count": len(pins),
                "heater_count": len(heaters), "stepper_count": len(steppers)}

    def fn_render_laser(tid, d, u):
        req = ("sheet_w", "sheet_h", "kerf", "parts")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        sw = u.int_in(d.get("sheet_w"), 1, 100000)
        sh = u.int_in(d.get("sheet_h"), 1, 100000)
        kerf = u.int_in(d.get("kerf"), 0, 10000)
        parts = d.get("parts")
        if sw is None or sh is None or kerf is None or not isinstance(parts, list):
            return u.inv(tid, "bad_input")
        norm = []
        for p in parts:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_input")
            w, h = u.int_in(p.get("w"), 1, 100000), u.int_in(p.get("h"), 1, 100000)
            rot = p.get("rot", False)
            if w is None or h is None or not isinstance(rot, bool):
                return u.inv(tid, "bad_input")
            norm.append((w, h, rot))
        order = sorted(norm, key=lambda t: (-(t[0] * t[1]), -max(t[0], t[1]), -t[0], -t[1]))
        placements = []
        cur_y = shelf_h = cur_x = 0
        has_shelf = False
        used_area = 0
        for w, h, rot in order:
            used_area += w * h
            pw, ph = w, h
            if rot and (pw > sw or ph > sh) and (h <= sw and w <= sh):
                pw, ph = h, w
            if pw > sw or ph > sh:
                return u.inv(tid, "does_not_fit")
            if not has_shelf:
                x = y = 0
            else:
                x = cur_x + kerf if cur_x > 0 else 0
                if x + pw > sw:
                    y = cur_y + shelf_h + kerf
                    x = 0
                    if y + ph > sh:
                        return u.inv(tid, "does_not_fit")
                    cur_y, shelf_h, cur_x = y, ph, pw
                    placements.append({"x": x, "y": y, "w": pw, "h": ph})
                    continue
                y = cur_y
            if y + ph > sh or x + pw > sw:
                return u.inv(tid, "does_not_fit")
            if ph > shelf_h:
                shelf_h = ph
            cur_x = x + pw
            has_shelf = True
            placements.append({"x": x, "y": y, "w": pw, "h": ph})
        sheet_area = sw * sh
        yield_pct = u.div_he(100 * used_area, sheet_area)
        return {"task_id": tid, "status": "valid", "placed": len(placements),
                "used_area": used_area, "sheet_area": sheet_area,
                "yield_pct": yield_pct, "scrap_pct": 100 - yield_pct,
                "placements": placements}

    def fn_render_leadscrew(tid, d, u):
        req = ("pitch_um", "starts", "steps_per_rev", "nozzle_um")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        pitch = u.int_in(d.get("pitch_um"), 1, 1000000)
        starts = u.int_in(d.get("starts"), 1, 1000)
        spr = u.int_in(d.get("steps_per_rev"), 1, 100000)
        noz = u.int_in(d.get("nozzle_um"), 1, 100000)
        if pitch is None or starts is None or spr is None or noz is None:
            return u.inv(tid, "bad_input")
        step_num = pitch * starts
        hi = (noz * 3) // 4
        layers = []
        for layer in range(40, hi + 1, 40):
            if (layer * spr) % step_num == 0:
                layers.append(layer)
        return {"task_id": tid, "status": "valid", "step_num": step_num,
                "step_den": spr, "layer_heights_um": layers, "count": len(layers)}

    def fn_render_led(tid, d, u):
        req = ("vcc_mv", "vf_mv", "count", "target_ma", "rating_mw")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        vcc = u.int_in(d.get("vcc_mv"), 1, 100000)
        vf = u.int_in(d.get("vf_mv"), 1, 100000)
        count = u.int_in(d.get("count"), 1, 1000)
        ma = u.int_in(d.get("target_ma"), 1, 10000)
        rating = u.int_in(d.get("rating_mw"), 1, 1000000)
        if vcc is None or vf is None or count is None or ma is None or rating is None:
            return u.inv(tid, "bad_input")
        dv = vcc - count * vf
        if dv <= 0:
            return u.inv(tid, "vcc_not_above_vf")
        mant = (10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30,
                33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91)
        best_diff = None
        best_mohm = None
        for dec in range(0, 7):
            for m in mant:
                e = m * 100 * (10 ** dec)
                diff = abs(e * ma - 1000 * dv)
                if best_diff is None or diff <= best_diff:
                    best_diff = diff
                    best_mohm = e
        if 2 * ma * ma * best_mohm > rating * 1000000:
            return u.inv(tid, "power_exceeds_derating")
        return {"task_id": tid, "status": "valid", "dv_mv": dv,
                "resistor_mohm": best_mohm, "power_mw_num": ma * ma * best_mohm,
                "power_mw_den": 1000000, "within_half_rating": True}

    def fn_render_midi(tid, d, u):
        req = ("messages",)
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        msgs = d.get("messages")
        if not isinstance(msgs, list):
            return u.inv(tid, "bad_input")
        seen = set()
        cc_count = note_count = 0
        for it in msgs:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            ch = u.int_in(it.get("channel"), 0, 15)
            if ch is None:
                return u.inv(tid, "channel_out_of_range")
            kind = u.str_id(it.get("kind"))
            if kind not in ("cc", "note"):
                return u.inv(tid, "bad_input")
            num = u.int_in(it.get("number"), 0, 127)
            if num is None:
                return u.inv(tid, "number_out_of_range")
            preset = u.str_id(it.get("preset"))
            if preset is None:
                return u.inv(tid, "bad_input")
            key = (ch, kind, num)
            if key in seen:
                return u.inv(tid, "duplicate_assignment")
            seen.add(key)
            if kind == "cc":
                cc_count += 1
            else:
                note_count += 1
        return {"task_id": tid, "status": "valid", "message_count": len(msgs),
                "cc_count": cc_count, "note_count": note_count}

    RENDER_FNS = {
        "ops-maker-klipper-printer-cfg-qa": fn_render_klipper,
        "ops-maker-laser-bed-nest-waste": fn_render_laser,
        "ops-maker-leadscrew-z-magic-num": fn_render_leadscrew,
        "ops-maker-led-series-resistor": fn_render_led,
        "ops-maker-midi-cc-map-conflict": fn_render_midi,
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
