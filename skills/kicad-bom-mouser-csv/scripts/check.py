#!/usr/bin/env python3
"""Clean-room independent verifier for kicad-bom-mouser-csv."""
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
    def fn_check_kicad(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        pairs = []
        if "rows" in d and d.get("rows") is not None:
            rows = d.get("rows")
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "bad_value")
            for it in rows:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_value")
                m, f, ds = it.get("mpn"), it.get("footprint"), it.get("designators")
                if not (isinstance(m, str) and isinstance(f, str) and isinstance(ds, str)):
                    return u.inv(tid, "bad_value")
                m, f = m.strip(), f.strip()
                cnt = 0
                for x in ds.replace(";", ",").replace("|", ",").split(","):
                    if x.strip():
                        cnt += 1
                if m == "" or cnt == 0:
                    return u.inv(tid, "bad_value")
                pairs.append((m, f, cnt))
        elif "bom_csv" in d and d.get("bom_csv") is not None:
            raw = d.get("bom_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_value")
            rows = u.parse_csv(raw, ("designators", "mpn", "footprint"))
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_value")
            for row in rows:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_value")
                ds, m, f = row[0], row[1], row[2]
                if not (isinstance(ds, str) and isinstance(m, str) and isinstance(f, str)):
                    return u.inv(tid, "bad_value")
                m, f = m.strip(), f.strip()
                cnt = 0
                for x in ds.replace(";", ",").replace("|", ",").split(","):
                    if x.strip():
                        cnt += 1
                if m == "" or cnt == 0:
                    return u.inv(tid, "bad_value")
                pairs.append((m, f, cnt))
        else:
            return u.need(tid, ["rows"])
        totals = {}
        for m, f, cnt in pairs:
            k = (m, f)
            totals[k] = totals.get(k, 0) + cnt
        out, total = [], 0
        for k in sorted(totals):
            q = totals[k]
            total += q
            out.append({"mpn": k[0], "footprint": k[1], "qty": q})
        return {"task_id": tid, "status": "valid", "groups": out, "total_qty": total}

    def fn_check_kerf(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("material", "thickness_um", "kerf_um", "panel_area_cm2", "sheet_area_cm2", "panel_count")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        mat = u.str_id(d.get("material"))
        if mat != "plywood" and mat != "acrylic":
            return u.inv(tid, "bad_value")
        th = u.int_in(d.get("thickness_um"), 1, 1000000)
        kf = u.int_in(d.get("kerf_um"), 0, 1000000)
        pa = u.int_in(d.get("panel_area_cm2"), 1, 1000000000)
        sa = u.int_in(d.get("sheet_area_cm2"), 1, 1000000000)
        pc = u.int_in(d.get("panel_count"), 1, 100000)
        if None in (th, kf, pa, sa, pc):
            return u.inv(tid, "bad_value")
        if kf >= th or pa * pc > sa:
            return u.inv(tid, "bad_value")
        util = u.div_he(pa * pc * 10000, sa)
        return {"task_id": tid, "status": "valid", "material": mat, "tab_width_um": th + kf, "slot_width_um": th - kf, "sheet_utilization_pct_x100": util}

    def fn_check_plate(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("parts", "bed_w_mm", "bed_d_mm", "skirt_mm")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        bw = u.int_in(d.get("bed_w_mm"), 1, 1000000)
        bd = u.int_in(d.get("bed_d_mm"), 1, 1000000)
        sk = u.int_in(d.get("skirt_mm"), 0, 1000000)
        if bw is None or bd is None or sk is None:
            return u.inv(tid, "bad_value")
        raw = d.get("parts")
        if not isinstance(raw, list) or len(raw) == 0:
            return u.inv(tid, "bad_value")
        ids, parts = set(), []
        for it in raw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_value")
            pid = u.str_id(it.get("id"))
            w = u.int_in(it.get("w_mm"), 1, 1000000)
            dp = u.int_in(it.get("d_mm"), 1, 1000000)
            if pid is None or w is None or dp is None or pid in ids:
                return u.inv(tid, "bad_value")
            ids.add(pid)
            W, D = w + sk, dp + sk
            if W > bw or D > bd:
                return u.inv(tid, "bad_value")
            parts.append((pid, W, D))
        parts.sort(key=lambda t: (-t[2], -t[1], t[0]))
        bins = []
        for pid, W, D in parts:
            done = False
            for binp in bins:
                for sh in binp["shelves"]:
                    if sh[1] >= D and sh[2] + W <= bw:
                        binp["items"].append({"id": pid, "x_mm": sh[2], "y_mm": sh[0]})
                        sh[2] += W
                        done = True
                        break
                if done:
                    break
                if binp["used"] + D <= bd:
                    binp["shelves"].append([binp["used"], D, W])
                    binp["items"].append({"id": pid, "x_mm": 0, "y_mm": binp["used"]})
                    binp["used"] += D
                    done = True
                    break
            if not done:
                bins.append({"shelves": [[0, D, W]], "used": D, "items": [{"id": pid, "x_mm": 0, "y_mm": 0}]})
        out = [{"placements": b["items"]} for b in bins]
        return {"task_id": tid, "status": "valid", "plates": out, "plate_count": len(out)}

    def fn_check_timer(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("target_hz", "duty_pct", "tolerance_pct")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        target = u.int_in(d.get("target_hz"), 1, 5000000)
        duty = u.int_in(d.get("duty_pct"), 1, 100)
        tol = u.int_in(d.get("tolerance_pct"), 0, 50)
        if target is None or duty is None or tol is None:
            return u.inv(tid, "bad_value")
        bases = (100, 110, 120, 130, 150, 160, 180, 200, 220, 240, 270, 300, 330, 360, 390, 430, 470, 510, 560, 620, 680, 750, 820, 910)
        rvals = []
        for dec in range(1, 5):
            mult = 10 ** dec
            for b in bases:
                rvals.append(b * mult)
        caps = (1000, 2200, 4700, 10000, 22000, 47000, 100000, 220000, 470000, 1000000)
        f_num, tol_x, duty_x = 1440000000000, tol * 100, duty * 100
        chosen, chosen_key = None, None
        for c in caps:
            for r1 in rvals:
                for r2 in rvals:
                    s = r1 + 2 * r2
                    dval = u.div_he((r1 + r2) * 10000, s)
                    derr = abs(dval - duty_x)
                    if derr > tol_x:
                        continue
                    den = s * c
                    diff = f_num - target * den
                    if diff < 0:
                        diff = -diff
                    ferr = u.div_he(diff * 10000, target * den)
                    if ferr > tol_x:
                        continue
                    key = (ferr, derr, r1, r2, c)
                    if chosen_key is None or key < chosen_key:
                        chosen_key, chosen = key, (r1, r2, c, den, dval, ferr, derr)
        if chosen is None:
            return u.inv(tid, "bad_value")
        r1, r2, c, den, dval, ferr, derr = chosen
        return {"task_id": tid, "status": "valid", "r1_ohm": r1, "r2_ohm": r2, "c_pf": c, "freq_hz_x100": u.div_he(f_num * 100, den), "duty_pct_x100": dval, "freq_error_pct_x100": ferr, "duty_error_pct_x100": derr}

    def fn_check_room(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("length_cm", "width_cm", "height_cm", "rt60_ms")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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
        found = []
        for nx in range(limx + 1):
            for ny in range(limy + 1):
                for nz in range(limz + 1):
                    count = (nx > 0) + (ny > 0) + (nz > 0)
                    if count == 0:
                        continue
                    num = nx * nx * W2 * H2 + ny * ny * L2 * H2 + nz * nz * L2 * W2
                    hz100 = math.isqrt((1715000 * 1715000 * num) // B)
                    if hz100 > mx * 100:
                        continue
                    kind = "axial" if count == 1 else ("tangential" if count == 2 else "oblique")
                    found.append((hz100, nx, ny, nz, kind))
                    if len(found) > 2000:
                        return u.inv(tid, "bad_value")
        found.sort()
        clusters, i, total = [], 0, len(found)
        while i < total:
            hz = found[i][0]
            j = i + 1
            while j < total and found[j][0] == hz:
                j += 1
            if j - i > 1:
                clusters.append({"hz_x100": hz, "count": j - i})
            i = j
        modes = [{"nx": nx, "ny": ny, "nz": nz, "hz_x100": hz, "kind": kind} for hz, nx, ny, nz, kind in found]
        wh = u.div_he(W * 100, H)
        lw = u.div_he(L * 100, W)
        fit = (wh >= 120 and wh <= 180 and lw >= 130 and lw <= 200)
        return {"task_id": tid, "status": "valid", "mode_count": len(modes), "modes": modes, "coincident_clusters": clusters, "bolt_fit": fit, "bolt_wh_ratio_x100": wh, "bolt_lw_ratio_x100": lw}

    CHECK_FNS = {
        "kicad-bom-mouser-csv": fn_check_kicad,
        "laser-cut-kerf-table": fn_check_kerf,
        "ops-maker-3dprint-plate-pack-xy": fn_check_plate,
        "ops-maker-555-timer-rc-values": fn_check_timer,
        "ops-maker-acoustic-room-modes": fn_check_room,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_antenna(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in ("freq_mhz", "vf_pct") if d.get(k) is None]
        if need:
            return u.need(tid, need)
        freq = u.int_in(d.get("freq_mhz"), 1, 100000)
        vp = u.int_in(d.get("vf_pct"), 1, 100)
        if freq is None or vp is None:
            return u.inv(tid, "bad_int")
        speed = 299792458000
        half = u.div_he(speed * vp, freq * 200000000)
        quarter = u.div_he(speed * vp, freq * 400000000)
        return {
            "task_id": tid,
            "status": "valid",
            "freq_mhz": freq,
            "vf_pct": vp,
            "total_length_mm": half,
            "leg_length_mm": quarter,
            "radial_length_mm": quarter,
            "radials": 4,
            "total_radial_wire_mm": quarter * 4,
            "total_length_ft_milli": u.div_he(half * 1250, 381),
            "leg_length_ft_milli": u.div_he(quarter * 1250, 381),
            "radial_length_ft_milli": u.div_he(quarter * 1250, 381),
        }

    def fn_check_aquascape(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in ("length_cm", "width_cm", "front_cm", "back_cm") if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        lv = u.int_in(d.get("length_cm"), 10, 500)
        wv = u.int_in(d.get("width_cm"), 10, 500)
        fv = u.int_in(d.get("front_cm"), 1, 200)
        bv = u.int_in(d.get("back_cm"), 1, 200)
        if lv is None or wv is None or fv is None or bv is None:
            return u.inv(tid, "bad_int")
        ml = u.div_he(lv * wv * (fv + bv), 2)
        return {
            "task_id": tid,
            "status": "valid",
            "length_cm": lv,
            "width_cm": wv,
            "front_cm": fv,
            "back_cm": bv,
            "volume_ml": ml,
            "volume_l_x100": u.div_he(ml, 10),
            "bags_3l": (ml + 2999) // 3000,
            "bags_9l": (ml + 8999) // 9000,
        }

    def fn_check_battery(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in ("s", "p", "v_nom_mv", "v_full_mv", "v_cut_mv", "cap_mah", "max_ma", "mass_g") if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sv = u.int_in(d.get("s"), 1, 100)
        pv = u.int_in(d.get("p"), 1, 100)
        nv = u.int_in(d.get("v_nom_mv"), 500, 5000)
        fv = u.int_in(d.get("v_full_mv"), 500, 5000)
        cv = u.int_in(d.get("v_cut_mv"), 500, 5000)
        capv = u.int_in(d.get("cap_mah"), 50, 200000)
        amv = u.int_in(d.get("max_ma"), 50, 200000)
        mv = u.int_in(d.get("mass_g"), 1, 2000)
        if sv is None or pv is None or nv is None or fv is None or cv is None or capv is None or amv is None or mv is None:
            return u.inv(tid, "bad_int")
        pnom = sv * nv
        pcap = pv * capv
        pmax = pv * amv
        return {
            "task_id": tid,
            "status": "valid",
            "pack_nominal_mv": pnom,
            "pack_full_mv": sv * fv,
            "pack_cutoff_mv": sv * cv,
            "pack_capacity_mah": pcap,
            "pack_wh_mwh": u.div_he(pnom * pcap, 1000),
            "pack_wh_round": u.div_he(pnom * pcap, 1000000),
            "pack_mass_g": sv * pv * mv,
            "pack_max_ma": pmax,
            "required_rating_a": (pmax + 999) // 1000,
        }

    def fn_check_belt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in ("step_deg_x100", "microstep", "pitch_mm_x100", "pulley_teeth") if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        dv = u.int_in(d.get("step_deg_x100"), 1, 36000)
        mv = u.int_in(d.get("microstep"), 1, 256)
        pv = u.int_in(d.get("pitch_mm_x100"), 10, 10000)
        tv = u.int_in(d.get("pulley_teeth"), 1, 500)
        if dv is None or mv is None or pv is None or tv is None:
            return u.inv(tid, "bad_int")
        return {
            "task_id": tid,
            "status": "valid",
            "steps_per_mm_x1000": u.div_he(3600000 * mv * 1000, dv * pv * tv),
            "rotation_distance_mm_x100": pv * tv,
            "microsteps_per_rev": u.div_he(36000 * mv, dv),
        }

    def fn_check_cnc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in ("sfm", "dia_mm_x100", "flutes", "chipload_mm_x1000", "doc_mm_x100", "min_rpm", "max_rpm") if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sv = u.int_in(d.get("sfm"), 10, 5000)
        dv = u.int_in(d.get("dia_mm_x100"), 50, 10000)
        fv = u.int_in(d.get("flutes"), 1, 12)
        cv = u.int_in(d.get("chipload_mm_x1000"), 1, 1000)
        docv = u.int_in(d.get("doc_mm_x100"), 1, 10000)
        lov = u.int_in(d.get("min_rpm"), 1000, 30000)
        hiv = u.int_in(d.get("max_rpm"), 1000, 60000)
        if sv is None or dv is None or fv is None or cv is None or docv is None or lov is None or hiv is None:
            return u.inv(tid, "bad_int")
        if lov > hiv:
            return u.inv(tid, "bad_range")
        rawrpm = u.div_he(sv * 3048 * 113 * 10, 355 * dv)
        clampedv = 0
        rpmv = rawrpm
        if rpmv < lov:
            rpmv = lov
            clampedv = 1
        elif rpmv > hiv:
            rpmv = hiv
            clampedv = 1
        feedv = u.div_he(rpmv * fv * cv, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "rpm_raw": rawrpm,
            "rpm": rpmv,
            "clamped": clampedv,
            "feed_mm_per_min": feedv,
            "mrr_cm3_min_x1000": u.div_he(feedv * dv * docv, 10000),
            "mrr_cm3_min_x1": u.div_he(feedv * dv * docv, 10000000),
        }

    CHECK_FNS = {
        "ops-maker-antenna-dipole-length": fn_check_antenna,
        "ops-maker-aquascape-hardscape-wt": fn_check_aquascape,
        "ops-maker-battery-series-parallel": fn_check_battery,
        "ops-maker-belt-pulley-steps-mm": fn_check_belt,
        "ops-maker-cnc-chipload-rpm-calc": fn_check_cnc,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_ffmpeg_gif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("width", "height", "fps", "duration_ms")
        missing = []
        for k in required:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        permitted = {"width", "height", "fps", "duration_ms", "max_width"}
        for k in d:
            if k not in permitted:
                return u.inv(tid, "bad_field")
        width = u.int_in(d["width"], 1, 8192)
        if width is None:
            return u.inv(tid, "bad_width")
        height = u.int_in(d["height"], 1, 8192)
        if height is None:
            return u.inv(tid, "bad_height")
        fps = u.int_in(d["fps"], 1, 240)
        if fps is None:
            return u.inv(tid, "bad_fps")
        duration = u.int_in(d["duration_ms"], 1, 600000)
        if duration is None:
            return u.inv(tid, "bad_duration")
        max_w = 1280
        if "max_width" in d and d["max_width"] is not None:
            max_w = u.int_in(d["max_width"], 1, 8192)
            if max_w is None:
                return u.inv(tid, "bad_max_width")
        out_w = min(width, max_w)
        out_h = max(1, u.div_he(height * out_w, width))
        out_fps = min(fps, 60)
        approx = "%d.%03d" % (duration // 1000, duration % 1000)
        graph = ("[0:v]fps=%d,scale=%d:%d:flags=lanczos,split[a][b];"
                 "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer" % (out_fps, out_w, out_h))
        args = ["ffmpeg", "-y", "-hide_banner", "-i", "input", "-t", approx,
                "-filter_complex", graph, "-loop", "0", "out.gif"]
        return {"task_id": tid, "status": "valid", "width": out_w, "height": out_h,
                "fps": out_fps, "duration_ms": duration, "argv": args}

    def fn_check_font_subset(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("text", "cmap")
        if any(k not in d or d[k] is None for k in required):
            return u.need(tid, [k for k in required if k not in d or d[k] is None])
        for k in d:
            if k not in {"text", "cmap"}:
                return u.inv(tid, "bad_field")
        text = d["text"]
        if not isinstance(text, str) or not (1 <= len(text) <= 1000):
            return u.inv(tid, "bad_text")
        cmap = d["cmap"]
        if not isinstance(cmap, list) or not (1 <= len(cmap) <= 4096):
            return u.inv(tid, "bad_cmap")
        available = set()
        for entry in cmap:
            if type(entry) is not int or not (0 <= entry <= 1114111):
                return u.inv(tid, "bad_cmap")
            available.add(entry)
        codepoints = sorted(set(ord(c) for c in text))
        missing = [cp for cp in codepoints if cp not in available]
        runs = []
        for cp in codepoints:
            if runs and cp == runs[-1][1] + 1:
                runs[-1][1] = cp
            else:
                runs.append([cp, cp])
        labels = []
        for lo, hi in runs:
            labels.append("U+%X" % lo if lo == hi else "U+%X-%X" % (lo, hi))
        css = "unicode-range: " + ",".join(labels) + ";"
        return {"task_id": tid, "status": "valid", "codepoints": codepoints,
                "missing": missing, "glyph_ok": not missing,
                "css_unicode_range": css}

    def fn_check_filament_cost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("e_mm", "d_um", "density_mg_cm3", "price_cents_per_kg")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in set(required):
                return u.inv(tid, "bad_field")
        e_mm = u.int_in(d["e_mm"], 0, 1000000)
        if e_mm is None:
            return u.inv(tid, "bad_extrusion")
        diameter = u.int_in(d["d_um"], 100, 5000)
        if diameter is None:
            return u.inv(tid, "bad_diameter")
        density = u.int_in(d["density_mg_cm3"], 100, 30000)
        if density is None:
            return u.inv(tid, "bad_density")
        price = u.int_in(d["price_cents_per_kg"], 0, 1000000)
        if price is None:
            return u.inv(tid, "bad_price")
        d_sq = diameter * diameter
        mass_num = e_mm * 355 * d_sq * density
        mass_mg = u.div_he(mass_num, 113 * 4000000000)
        cost_cents = u.div_he(mass_num * price, 113 * 4000000000000000)
        return {"task_id": tid, "status": "valid", "extrusion_mm": e_mm,
                "mass_mg": mass_mg, "cost_cents": cost_cents}

    def fn_check_z_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("z_um", "feed_mm_min", "max_gap_um", "retract_um", "max_retract_um", "fan_percent", "bridging")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in set(required):
                return u.inv(tid, "bad_field")
        zr = d["z_um"]
        if not isinstance(zr, list) or not (1 <= len(zr) <= 1000):
            return u.inv(tid, "bad_z")
        zs = []
        for v in zr:
            if type(v) is not int or not (1 <= v <= 1000000):
                return u.inv(tid, "bad_z")
            zs.append(v)
        fr = d["feed_mm_min"]
        if not isinstance(fr, list) or not (1 <= len(fr) <= 1000):
            return u.inv(tid, "bad_feed")
        feeds = []
        for v in fr:
            if type(v) is not int or not (1 <= v <= 1000000):
                return u.inv(tid, "bad_feed")
            feeds.append(v)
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
        if type(d["bridging"]) is not bool:
            return u.inv(tid, "bad_bridging")
        nonmono = any(b < a for a, b in zip(zs, zs[1:]))
        gap = any(b - a > max_gap for a, b in zip(zs, zs[1:]))
        excessive = retract > max_retract
        zero_bridge = d["bridging"] and fan == 0
        return {"task_id": tid, "status": "valid", "layers": len(zs),
                "z_nonmonotonic": nonmono, "z_gap": gap,
                "max_feed_mm_min": max(feeds), "excessive_retract": excessive,
                "zero_fan_bridge": zero_bridge,
                "ok": not (nonmono or gap or excessive or zero_bridge)}

    def fn_check_gerber_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("files", "copper_layers", "unit")
        missing_fields = [k for k in required if k not in d or d[k] is None]
        if missing_fields:
            return u.need(tid, missing_fields)
        for k in d:
            if k not in {"files", "copper_layers", "unit"}:
                return u.inv(tid, "bad_field")
        files = d["files"]
        if not isinstance(files, list) or not (1 <= len(files) <= 256):
            return u.inv(tid, "bad_files")
        for item in files:
            if not isinstance(item, str) or not (1 <= len(item) <= 80):
                return u.inv(tid, "bad_files")
        layers = u.int_in(d["copper_layers"], 2, 32)
        if layers is None:
            return u.inv(tid, "bad_layers")
        unit = d["unit"]
        if not isinstance(unit, str) or unit not in ("mm", "in"):
            return u.inv(tid, "bad_unit")
        names = set(files)
        required_names = ["F.Cu", "B.Cu", "Edge.Cuts", "F.Mask", "B.Mask", "F.SilkS", "B.SilkS"] + ["In%d.Cu" % i for i in range(1, layers - 1)]
        missing_layers = sorted([n for n in required_names if n not in names])
        has_drill = any(n.lower().endswith(".drl") or n.lower().endswith(".xln") for n in files)
        unit_ok = unit == "mm"
        return {"task_id": tid, "status": "valid", "copper_layers": layers,
                "missing_layers": missing_layers, "missing_drill": not has_drill,
                "unit_ok": unit_ok, "qa_ok": len(missing_layers) == 0 and has_drill and unit_ok}

    CHECK_FNS = {
        "ops-maker-ffmpeg-gif-palette-cmd": fn_check_ffmpeg_gif,
        "ops-maker-font-woff2-subset-plan": fn_check_font_subset,
        "ops-maker-gcode-filament-cost": fn_check_filament_cost,
        "ops-maker-gcode-z-layer-audit": fn_check_z_audit,
        "ops-maker-kicad-gerber-drill-qa": fn_check_gerber_qa,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_klipper(tid, d, u):
        req = ("pins", "heaters", "steppers")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        p_list = d.get("pins")
        h_list = d.get("heaters")
        s_list = d.get("steppers")
        if not isinstance(p_list, list) or not isinstance(h_list, list) or not isinstance(s_list, list):
            return u.inv(tid, "bad_input")
        used_pins = set()
        for item in p_list:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            pin = u.str_id(item.get("pin"))
            sec = u.str_id(item.get("section"))
            if pin is None or sec is None:
                return u.inv(tid, "bad_input")
            if pin in used_pins:
                return u.inv(tid, "duplicate_pin")
            used_pins.add(pin)
        for item in h_list:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            mx = u.int_in(item.get("max_temp"), 1, 1000)
            ceiling = u.int_in(item.get("ceiling"), 1, 1000)
            if mx is None or ceiling is None:
                return u.inv(tid, "bad_input")
            if mx > ceiling:
                return u.inv(tid, "temp_over_ceiling")
        for item in s_list:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            mn = u.int_in(item.get("min"), -100000, 100000)
            mx = u.int_in(item.get("max"), -100000, 100000)
            if mn is None or mx is None or mn > mx:
                return u.inv(tid, "bad_stepper")
        return {"task_id": tid, "status": "valid", "pin_count": len(p_list),
                "heater_count": len(h_list), "stepper_count": len(s_list)}

    def fn_check_laser(tid, d, u):
        req = ("sheet_w", "sheet_h", "kerf", "parts")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        sw = u.int_in(d.get("sheet_w"), 1, 100000)
        sh = u.int_in(d.get("sheet_h"), 1, 100000)
        kerf = u.int_in(d.get("kerf"), 0, 10000)
        parts = d.get("parts")
        if sw is None or sh is None or kerf is None or not isinstance(parts, list):
            return u.inv(tid, "bad_input")
        items = []
        for raw in parts:
            if not isinstance(raw, dict):
                return u.inv(tid, "bad_input")
            w = u.int_in(raw.get("w"), 1, 100000)
            h = u.int_in(raw.get("h"), 1, 100000)
            rot = raw.get("rot", False)
            if w is None or h is None or not isinstance(rot, bool):
                return u.inv(tid, "bad_input")
            items.append((w, h, rot))
        items = sorted(items, key=lambda t: (-(t[0] * t[1]), -max(t[0], t[1]), -t[0], -t[1]))
        placed = []
        row_y = row_h = cursor_x = 0
        row_open = False
        area = 0
        for w, h, rot in items:
            area += w * h
            pw, ph = w, h
            if rot and (pw > sw or ph > sh) and (h <= sw and w <= sh):
                pw, ph = h, w
            if pw > sw or ph > sh:
                return u.inv(tid, "does_not_fit")
            if not row_open:
                px = py = 0
            else:
                px = cursor_x + kerf if cursor_x > 0 else 0
                if px + pw > sw:
                    py = row_y + row_h + kerf
                    px = 0
                    if py + ph > sh:
                        return u.inv(tid, "does_not_fit")
                    row_y, row_h, cursor_x = py, ph, pw
                    placed.append({"x": px, "y": py, "w": pw, "h": ph})
                    continue
                py = row_y
            if py + ph > sh or px + pw > sw:
                return u.inv(tid, "does_not_fit")
            if ph > row_h:
                row_h = ph
            cursor_x = px + pw
            row_open = True
            placed.append({"x": px, "y": py, "w": pw, "h": ph})
        sheet_area = sw * sh
        yp = u.div_he(100 * area, sheet_area)
        return {"task_id": tid, "status": "valid", "placed": len(placed),
                "used_area": area, "sheet_area": sheet_area, "yield_pct": yp,
                "scrap_pct": 100 - yp, "placements": placed}

    def fn_check_leadscrew(tid, d, u):
        req = ("pitch_um", "starts", "steps_per_rev", "nozzle_um")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        pitch = u.int_in(d.get("pitch_um"), 1, 1000000)
        starts = u.int_in(d.get("starts"), 1, 1000)
        spr = u.int_in(d.get("steps_per_rev"), 1, 100000)
        noz = u.int_in(d.get("nozzle_um"), 1, 100000)
        if pitch is None or starts is None or spr is None or noz is None:
            return u.inv(tid, "bad_input")
        num = pitch * starts
        limit = (noz * 3) // 4
        heights = []
        for val in range(40, limit + 1, 40):
            if val * spr % num == 0:
                heights.append(val)
        return {"task_id": tid, "status": "valid", "step_num": num,
                "step_den": spr, "layer_heights_um": heights, "count": len(heights)}

    def fn_check_led(tid, d, u):
        req = ("vcc_mv", "vf_mv", "count", "target_ma", "rating_mw")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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
        series = (10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30,
                  33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91)
        chosen = None
        chosen_err = None
        for decade in range(0, 7):
            for base in series:
                candidate = base * 100 * (10 ** decade)
                err = abs(candidate * ma - 1000 * dv)
                if chosen_err is None or err <= chosen_err:
                    chosen_err = err
                    chosen = candidate
        if 2 * ma * ma * chosen > rating * 1000000:
            return u.inv(tid, "power_exceeds_derating")
        return {"task_id": tid, "status": "valid", "dv_mv": dv,
                "resistor_mohm": chosen, "power_mw_num": ma * ma * chosen,
                "power_mw_den": 1000000, "within_half_rating": True}

    def fn_check_midi(tid, d, u):
        req = ("messages",)
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        msgs = d.get("messages")
        if not isinstance(msgs, list):
            return u.inv(tid, "bad_input")
        used = set()
        ccs = notes = 0
        for item in msgs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            ch = u.int_in(item.get("channel"), 0, 15)
            if ch is None:
                return u.inv(tid, "channel_out_of_range")
            kind = u.str_id(item.get("kind"))
            if kind not in ("cc", "note"):
                return u.inv(tid, "bad_input")
            number = u.int_in(item.get("number"), 0, 127)
            if number is None:
                return u.inv(tid, "number_out_of_range")
            src = u.str_id(item.get("preset"))
            if src is None:
                return u.inv(tid, "bad_input")
            key = (ch, kind, number)
            if key in used:
                return u.inv(tid, "duplicate_assignment")
            used.add(key)
            if kind == "cc":
                ccs += 1
            else:
                notes += 1
        return {"task_id": tid, "status": "valid", "message_count": len(msgs),
                "cc_count": ccs, "note_count": notes}

    CHECK_FNS = {
        "ops-maker-klipper-printer-cfg-qa": fn_check_klipper,
        "ops-maker-laser-bed-nest-waste": fn_check_laser,
        "ops-maker-leadscrew-z-magic-num": fn_check_leadscrew,
        "ops-maker-led-series-resistor": fn_check_led,
        "ops-maker-midi-cc-map-conflict": fn_check_midi,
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
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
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
