#!/usr/bin/env python3
"""Clean-room independent verifier for ops-maker-mouser-lcsc-alt-bom."""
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
  "ops-maker-mouser-lcsc-alt-bom": "ops-maker-mouser-lcsc-alt-bom",
  "ops-maker-opamp-gain-e96-pair": "ops-maker-opamp-gain-e96-pair",
  "ops-maker-osc-address-route-lint": "ops-maker-osc-address-route-lint",
  "ops-maker-print-icc-softproof-qa": "ops-maker-print-icc-softproof-qa",
  "ops-maker-quilt-block-fabric-math": "ops-maker-quilt-block-fabric-math",
  "ops-maker-rack-mount-patch-len": "ops-maker-rack-mount-patch-len",
  "ops-maker-resin-print-exposure": "ops-maker-resin-print-exposure",
  "ops-maker-resistor-color-code": "ops-maker-resistor-color-code",
  "ops-maker-sewing-yardage-cut": "ops-maker-sewing-yardage-cut",
  "ops-maker-shelf-sagulator-load": "ops-maker-shelf-sagulator-load",
  "ops-maker-smd-code-capacitor-lut": "ops-maker-smd-code-capacitor-lut",
  "ops-maker-solar-charge-mppt-size": "ops-maker-solar-charge-mppt-size",
  "ops-maker-soldering-reflow-curve": "ops-maker-soldering-reflow-curve",
  "ops-maker-speaker-box-vb-port": "ops-maker-speaker-box-vb-port",
  "ops-maker-spool-inventory-alert": "ops-maker-spool-inventory-alert",
  "svg-icon-viewbox-lint": "svg-icon-viewbox-lint",
  "video-edl-cutlist": "video-edl-cutlist"
}
REQ_FIELDS = {
  "ops-maker-mouser-lcsc-alt-bom": [
    "boards",
    "rows"
  ],
  "ops-maker-opamp-gain-e96-pair": [
    "topology",
    "target_gain_milli",
    "tol_bp",
    "rmin_ohm",
    "rmax_ohm"
  ],
  "ops-maker-osc-address-route-lint": [
    "routes"
  ],
  "ops-maker-print-icc-softproof-qa": [
    "width_px",
    "height_px",
    "print_w_tenths",
    "print_h_tenths",
    "dpi_min",
    "bit_depth",
    "color_space",
    "profile"
  ],
  "ops-maker-quilt-block-fabric-math": [
    "piece_type",
    "finished_eighths",
    "grid_cols",
    "grid_rows",
    "wof_eighths"
  ],
  "ops-maker-rack-mount-patch-len": [
    "switch_u",
    "patch_u",
    "tray_run_in",
    "slack_in",
    "port_pairs"
  ],
  "ops-maker-resin-print-exposure": [
    "height_mm",
    "layer_um",
    "exposure_ms",
    "lift_ms",
    "retract_ms",
    "base_layers",
    "base_exposure_ms",
    "resin_ml",
    "price_cents_per_l"
  ],
  "ops-maker-resistor-color-code": [
    "bands"
  ],
  "ops-maker-sewing-yardage-cut": [
    "usable_width_in",
    "pieces"
  ],
  "ops-maker-shelf-sagulator-load": [
    "span_in",
    "width_in",
    "thickness_16ths",
    "material",
    "load_type",
    "load_lbs"
  ],
  "ops-maker-smd-code-capacitor-lut": [
    "code",
    "kind"
  ],
  "ops-maker-solar-charge-mppt-size": [
    "voc_mv",
    "isc_ma",
    "wp",
    "ns",
    "np",
    "tmin_c",
    "coeff_ppm",
    "vmax_mv",
    "vb_mv",
    "imax_ma",
    "fuse_ma"
  ],
  "ops-maker-soldering-reflow-curve": [
    "liquidus_c"
  ],
  "ops-maker-speaker-box-vb-port": [
    "fs_chz",
    "qts_milli",
    "qes_milli",
    "vas_ml",
    "fb_chz",
    "box_w_mm",
    "box_h_mm",
    "box_d_mm",
    "panel_mm",
    "port_d_mm"
  ],
  "ops-maker-spool-inventory-alert": [
    "queue"
  ],
  "svg-icon-viewbox-lint": [
    "svg"
  ],
  "video-edl-cutlist": [
    "duration",
    "fps",
    "intervals"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-maker-mouser-lcsc-alt-bom": [
    "boards",
    "bom_csv",
    "rows"
  ],
  "ops-maker-opamp-gain-e96-pair": [
    "rmax_ohm",
    "rmin_ohm",
    "target_gain_milli",
    "tol_bp",
    "topology"
  ],
  "ops-maker-osc-address-route-lint": [
    "routes"
  ],
  "ops-maker-print-icc-softproof-qa": [
    "bit_depth",
    "color_space",
    "dpi_min",
    "height_px",
    "print_h_tenths",
    "print_w_tenths",
    "profile",
    "width_px"
  ],
  "ops-maker-quilt-block-fabric-math": [
    "finished_eighths",
    "grid_cols",
    "grid_rows",
    "piece_type",
    "wof_eighths"
  ],
  "ops-maker-rack-mount-patch-len": [
    "patch_u",
    "port_pairs",
    "slack_in",
    "switch_u",
    "tray_run_in"
  ],
  "ops-maker-resin-print-exposure": [
    "base_exposure_ms",
    "base_layers",
    "exposure_ms",
    "height_mm",
    "layer_um",
    "lift_ms",
    "price_cents_per_l",
    "resin_ml",
    "retract_ms"
  ],
  "ops-maker-resistor-color-code": [
    "bands"
  ],
  "ops-maker-sewing-yardage-cut": [
    "pieces",
    "usable_width_in"
  ],
  "ops-maker-shelf-sagulator-load": [
    "load_lbs",
    "load_type",
    "material",
    "span_in",
    "thickness_16ths",
    "width_in"
  ],
  "ops-maker-smd-code-capacitor-lut": [
    "code",
    "kind"
  ],
  "ops-maker-solar-charge-mppt-size": [
    "coeff_ppm",
    "fuse_ma",
    "imax_ma",
    "isc_ma",
    "np",
    "ns",
    "tmin_c",
    "vb_mv",
    "vmax_mv",
    "voc_mv",
    "wp"
  ],
  "ops-maker-soldering-reflow-curve": [
    "liquidus_c",
    "readings",
    "readings_csv"
  ],
  "ops-maker-speaker-box-vb-port": [
    "box_d_mm",
    "box_h_mm",
    "box_w_mm",
    "fb_chz",
    "fs_chz",
    "panel_mm",
    "port_d_mm",
    "qes_milli",
    "qts_milli",
    "vas_ml"
  ],
  "ops-maker-spool-inventory-alert": [
    "queue",
    "spools",
    "spools_csv"
  ],
  "svg-icon-viewbox-lint": [
    "svg"
  ],
  "video-edl-cutlist": [
    "duration",
    "fps",
    "intervals"
  ]
}.items()}
CSV_MODES = {
  "ops-maker-mouser-lcsc-alt-bom": [
    "rows",
    "bom_csv"
  ],
  "ops-maker-soldering-reflow-curve": [
    "readings",
    "readings_csv"
  ],
  "ops-maker-spool-inventory-alert": [
    "spools",
    "spools_csv"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_bom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        miss = []
        if "boards" not in d:
            miss.append("boards")
        if "rows" not in d and "bom_csv" not in d:
            miss.append("rows")
        if miss:
            return u.need(tid, miss)
        boards = u.int_in(d.get("boards"), 1, 10000)
        if boards is None:
            return u.inv(tid, "boards")
        data = []
        if d.get("rows") is not None:
            raw = d.get("rows")
            if not isinstance(raw, list) or len(raw) == 0:
                return u.inv(tid, "rows")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "rows")
                part = u.str_id(item.get("part"), cap=40)
                qty = u.int_in(item.get("qty"), 0, 10000)
                spares = u.int_in(item.get("spares"), 0, 1000)
                stock = u.int_in(item.get("stock"), 0, 1000000)
                moq = u.int_in(item.get("moq"), 1, 100000)
                cents = u.int_in(item.get("cents"), 1, 1000000)
                ok = item.get("ok")
                if None in (part, qty, spares, stock, moq, cents) or type(ok) is not bool:
                    return u.inv(tid, "rows")
                if ok is True:
                    data.append((part, qty, spares, stock, moq, cents))
        else:
            rows = u.parse_csv(d.get("bom_csv"), ("part", "qty", "spares", "stock", "moq", "cents", "ok"), max_rows=50)
            if rows is None:
                return u.inv(tid, "csv")
            for cells in rows:
                if not isinstance(cells, list) or len(cells) != 7:
                    return u.inv(tid, "csv")
                part = u.str_id(cells[0], cap=40)
                qty = u.csv_int(cells[1], 0, 10000)
                spares = u.csv_int(cells[2], 0, 1000)
                stock = u.csv_int(cells[3], 0, 1000000)
                moq = u.csv_int(cells[4], 1, 100000)
                cents = u.csv_int(cells[5], 1, 1000000)
                ok = u.csv_bool(cells[6])
                if None in (part, qty, spares, stock, moq, cents, ok):
                    return u.inv(tid, "csv")
                if ok:
                    data.append((part, qty, spares, stock, moq, cents))
        if len(data) == 0:
            return u.inv(tid, "rows")
        by_part = {}
        for part, qty, spares, stock, moq, cents in data:
            by_part.setdefault(part, []).append((qty, spares, stock, moq, cents))
        result = []
        total = 0
        for part in sorted(by_part.keys()):
            chosen = None
            for qty, spares, stock, moq, cents in by_part[part]:
                needed = qty * boards + spares
                if moq <= needed and needed <= stock:
                    rank = (cents, moq, needed)
                    if chosen is None or rank < chosen[0]:
                        chosen = (rank, needed, moq, cents)
            if chosen is None:
                return u.inv(tid, "no_tier")
            _, needed, moq, cents = chosen
            line = needed * cents
            total += line
            result.append({"part": part, "needed": needed, "tier_qty": moq, "unit_cents": cents, "line_cents": line})
        return {"task_id": tid, "status": "valid", "boards": boards, "items": result, "total_cents": total}

    def fn_check_opamp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        fields = ("topology", "target_gain_milli", "tol_bp", "rmin_ohm", "rmax_ohm")
        absent = [f for f in fields if f not in d]
        if absent:
            return u.need(tid, absent)
        topo = u.str_id(d.get("topology"), cap=8)
        if topo != "noninv" and topo != "inv":
            return u.inv(tid, "topology")
        target = u.int_in(d.get("target_gain_milli"), 1000, 1000000)
        if target is None:
            return u.inv(tid, "target_gain_milli")
        tol = u.int_in(d.get("tol_bp"), 0, 10000)
        if tol is None:
            return u.inv(tid, "tol_bp")
        rmin = u.int_in(d.get("rmin_ohm"), 100, 1000000)
        if rmin is None:
            return u.inv(tid, "rmin_ohm")
        rmax = u.int_in(d.get("rmax_ohm"), 100, 1000000)
        if rmax is None or rmin > rmax:
            return u.inv(tid, "rmax_ohm")
        base = tuple(int(x) for x in "100 102 105 107 110 113 115 118 121 124 127 130 133 137 140 143 147 150 154 158 162 165 169 174 178 182 187 191 196 200 205 210 215 221 226 232 237 243 249 255 261 267 274 280 287 294 301 309 316 324 332 340 348 357 365 374 383 392 402 412 422 432 442 453 464 475 487 499 511 523 536 549 562 576 590 604 619 634 649 665 681 698 715 732 750 768 787 806 825 845 866 887 909 931 953 976".split())
        vals = []
        for fac in (1, 10, 100, 1000, 10000):
            vals.extend([m * fac for m in base if rmin <= m * fac <= rmax])
        if len(vals) == 0:
            return u.inv(tid, "no_pair")
        best = None
        for rg in vals:
            for rf in vals:
                if topo == "noninv":
                    a = 1000 * (rg + rf)
                else:
                    a = 1000 * rf
                diff = abs(a - target * rg)
                if diff * 10000 > tol * rg * target:
                    continue
                if best is None:
                    best = (diff, rg, rf, a)
                    continue
                bd, brg, brf, _ = best
                lft = diff * brg
                rgt = bd * rg
                if lft < rgt or (lft == rgt and (rg + rf < brg + brf or (rg + rf == brg + brf and (rf < brf or (rf == brf and rg < brg))))):
                    best = (diff, rg, rf, a)
        if best is None:
            return u.inv(tid, "no_pair")
        diff, rg, rf, a = best
        return {"task_id": tid, "status": "valid", "topology": topo, "rg_ohm": rg, "rf_ohm": rf, "actual_gain_milli": u.div_he(a, rg), "error_bp": u.div_he(diff * 10000, rg * target)}

    def fn_check_osc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        if "routes" not in d:
            return u.need(tid, ["routes"])
        items = d.get("routes")
        if not isinstance(items, list) or len(items) == 0:
            return u.inv(tid, "routes")
        import re
        rx = re.compile(r"^/[A-Za-z0-9_.*?{}\[\]+\-]+(?:/[A-Za-z0-9_.*?{}\[\]+\-]+)*$")
        destinations = set()
        normalized = []
        for entry in items:
            if not isinstance(entry, dict):
                return u.inv(tid, "route")
            src = entry.get("src")
            dst = entry.get("dst")
            if not isinstance(src, str) or not isinstance(dst, str) or len(src) > 80 or len(dst) > 80:
                return u.inv(tid, "path")
            if rx.match(src) is None or rx.match(dst) is None:
                return u.inv(tid, "path")
            tags = u.str_id(entry.get("tags"), cap=8)
            if tags is None or len(tags) == 0:
                return u.inv(tid, "tags")
            for ch in tags:
                if ch not in "ifsb":
                    return u.inv(tid, "tags")
            if dst in destinations:
                return u.inv(tid, "dup_dest")
            destinations.add(dst)
            normalized.append({"src": src, "dst": dst, "tags": tags})
        normalized.sort(key=lambda x: (x["dst"], x["src"], x["tags"]))
        return {"task_id": tid, "status": "valid", "count": len(normalized), "routes": normalized}

    def fn_check_print(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        fields = ("width_px", "height_px", "print_w_tenths", "print_h_tenths", "dpi_min", "bit_depth", "color_space", "profile")
        absent = [f for f in fields if f not in d]
        if absent:
            return u.need(tid, absent)
        width_px = u.int_in(d.get("width_px"), 1, 1000000)
        if width_px is None:
            return u.inv(tid, "width_px")
        height_px = u.int_in(d.get("height_px"), 1, 1000000)
        if height_px is None:
            return u.inv(tid, "height_px")
        pw = u.int_in(d.get("print_w_tenths"), 1, 10000)
        if pw is None:
            return u.inv(tid, "print_w_tenths")
        ph = u.int_in(d.get("print_h_tenths"), 1, 10000)
        if ph is None:
            return u.inv(tid, "print_h_tenths")
        dpi_min = u.int_in(d.get("dpi_min"), 72, 2400)
        if dpi_min is None:
            return u.inv(tid, "dpi_min")
        bit_depth = u.int_in(d.get("bit_depth"), 1, 64)
        if bit_depth is None:
            return u.inv(tid, "bit_depth")
        cs = u.str_id(d.get("color_space"), cap=20)
        if cs != "sRGB" and cs != "AdobeRGB":
            return u.inv(tid, "color_space")
        prof = u.str_id(d.get("profile"), cap=20)
        if prof != "sRGB" and prof != "AdobeRGB":
            return u.inv(tid, "profile")
        if prof != cs:
            return u.inv(tid, "profile")
        if bit_depth != 16:
            return u.inv(tid, "bit_depth")
        if width_px * ph != height_px * pw:
            return u.inv(tid, "aspect")
        if width_px * 10 < dpi_min * pw or height_px * 10 < dpi_min * ph:
            return u.inv(tid, "dpi")
        return {"task_id": tid, "status": "valid", "width_px": width_px, "height_px": height_px, "print_w_tenths": pw, "print_h_tenths": ph, "dpi_w": u.div_he(width_px * 10, pw), "dpi_h": u.div_he(height_px * 10, ph), "bit_depth": bit_depth, "color_space": cs}

    def fn_check_quilt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        fields = ("piece_type", "finished_eighths", "grid_cols", "grid_rows", "wof_eighths")
        absent = [f for f in fields if f not in d]
        if absent:
            return u.need(tid, absent)
        pt = u.str_id(d.get("piece_type"), cap=10)
        if pt != "square" and pt != "hst" and pt != "qst":
            return u.inv(tid, "piece_type")
        fin = u.int_in(d.get("finished_eighths"), 8, 1000)
        if fin is None:
            return u.inv(tid, "finished_eighths")
        cols = u.int_in(d.get("grid_cols"), 1, 200)
        if cols is None:
            return u.inv(tid, "grid_cols")
        rows = u.int_in(d.get("grid_rows"), 1, 200)
        if rows is None:
            return u.inv(tid, "grid_rows")
        wof = u.int_in(d.get("wof_eighths"), 8, 1000)
        if wof is None:
            return u.inv(tid, "wof_eighths")
        if pt == "square":
            allow, mult = 4, 1
        elif pt == "hst":
            allow, mult = 7, 2
        else:
            allow, mult = 10, 4
        cut = fin + allow
        sq_strip = wof // cut
        if sq_strip < 1:
            return u.inv(tid, "wof_eighths")
        per_strip = sq_strip * mult
        units = cols * rows * mult
        strips = (units + per_strip - 1) // per_strip
        perimeter = 2 * (cols * fin + rows * fin)
        return {"task_id": tid, "status": "valid", "piece_type": pt, "cut_size_eighths": cut, "cut_size_thousandths": cut * 125, "units_needed": units, "pieces_per_strip": per_strip, "strip_count": strips, "perimeter_eighths": perimeter, "binding_inches": u.div_he(perimeter, 8), "binding_milli_inches": perimeter * 125}

    CHECK_FNS = {
        "ops-maker-mouser-lcsc-alt-bom": fn_check_bom,
        "ops-maker-opamp-gain-e96-pair": fn_check_opamp,
        "ops-maker-osc-address-route-lint": fn_check_osc,
        "ops-maker-print-icc-softproof-qa": fn_check_print,
        "ops-maker-quilt-block-fabric-math": fn_check_quilt,
    }
    return CHECK_FNS


def _init_b1():
    def check_rack_patch_len(tid, d, u):
        allowed = {"switch_u", "patch_u", "tray_run_in", "slack_in", "port_pairs"}
        req = ("switch_u", "patch_u", "tray_run_in", "slack_in", "port_pairs")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = sorted(f for f in req if f not in d)
        if miss:
            return u.need(tid, miss)
        bounds = (("switch_u", 1, 48), ("patch_u", 1, 48), ("tray_run_in", 0, 120), ("slack_in", 0, 36), ("port_pairs", 1, 48))
        vals = []
        for f, lo, hi in bounds:
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals.append(v)
        su, pu, tray, slack, pairs = vals
        gap = su - pu if su >= pu else pu - su
        quarters = 7 * gap + 4 * (tray + slack)
        required_ft = (quarters + 47) // 48
        if required_ft < 1:
            required_ft = 1
        if required_ft > 10:
            return u.inv(tid, "span_too_long")
        stds = (1, 2, 3, 5, 7, 10)
        cord_ft = 10
        for s in stds:
            if s >= required_ft:
                cord_ft = s
                break
        return {"task_id": tid, "status": "valid", "u_gap": gap, "distance_quarters_in": quarters, "required_ft": required_ft, "cord_ft": cord_ft, "port_pairs": pairs, "total_cord_ft": cord_ft * pairs}

    def check_resin_exposure(tid, d, u):
        allowed = {"height_mm", "layer_um", "exposure_ms", "lift_ms", "retract_ms", "base_layers", "base_exposure_ms", "resin_ml", "price_cents_per_l"}
        req = ("height_mm", "layer_um", "exposure_ms", "lift_ms", "retract_ms", "base_layers", "base_exposure_ms", "resin_ml", "price_cents_per_l")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = sorted(f for f in req if f not in d)
        if miss:
            return u.need(tid, miss)
        bounds = (("height_mm", 1, 1000), ("layer_um", 10, 500), ("exposure_ms", 100, 120000), ("lift_ms", 100, 60000), ("retract_ms", 100, 60000), ("base_layers", 0, 20), ("base_exposure_ms", 100, 600000), ("resin_ml", 0, 5000), ("price_cents_per_l", 1, 100000))
        vals = {}
        for f, lo, hi in bounds:
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals[f] = v
        layers = (vals["height_mm"] * 1000 + vals["layer_um"] - 1) // vals["layer_um"]
        if layers < 1:
            layers = 1
        eb = vals["base_layers"] if vals["base_layers"] < layers else layers
        reg = vals["exposure_ms"] + vals["lift_ms"] + vals["retract_ms"]
        base = vals["base_exposure_ms"] + vals["lift_ms"] + vals["retract_ms"]
        total_ms = (layers - eb) * reg + eb * base
        eta_seconds = (total_ms + 999) // 1000
        cost_cents = u.div_he(vals["resin_ml"] * vals["price_cents_per_l"], 1000)
        return {"task_id": tid, "status": "valid", "layers": layers, "base_layers_used": eb, "eta_ms": total_ms, "eta_seconds": eta_seconds, "cost_cents": cost_cents}

    def check_resistor_color(tid, d, u):
        allowed = {"bands"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        if "bands" not in d:
            return u.need(tid, ["bands"])
        c = d["bands"]
        if not isinstance(c, list):
            return u.inv(tid, "bad_field")
        n = len(c)
        if n not in (4, 5, 6):
            return u.inv(tid, "bad_field")
        for x in c:
            if not isinstance(x, str):
                return u.inv(tid, "bad_field")
        dig = {"black": 0, "brown": 1, "red": 2, "orange": 3, "yellow": 4, "green": 5, "blue": 6, "violet": 7, "grey": 8, "white": 9}
        mult = {"black": 0, "brown": 1, "red": 2, "orange": 3, "yellow": 4, "green": 5, "blue": 6, "violet": 7, "grey": 8, "white": 9, "gold": -1, "silver": -2}
        tol = {"brown": 100, "red": 200, "green": 50, "blue": 25, "violet": 10, "grey": 5, "gold": 500, "silver": 1000}
        temp = {"brown": 100, "red": 50, "orange": 15, "yellow": 25, "green": 20, "blue": 10, "violet": 5, "grey": 1}
        e24set = (10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91)
        if c[0] == "black" or c[0] not in dig or c[1] not in dig:
            return u.inv(tid, "bad_field")
        if n > 4:
            if c[2] not in dig:
                return u.inv(tid, "bad_field")
            sig = dig[c[0]] * 100 + dig[c[1]] * 10 + dig[c[2]]
            mc, tc_c = c[3], c[4]
        else:
            sig = dig[c[0]] * 10 + dig[c[1]]
            mc, tc_c = c[2], c[3]
        if mc not in mult or tc_c not in tol:
            return u.inv(tid, "bad_field")
        if n == 6:
            if c[5] not in temp:
                return u.inv(tid, "bad_field")
            tempco = temp[c[5]]
        else:
            tempco = 0
        ohms_m = sig * (10 ** (mult[mc] + 3))
        tbp = tol[tc_c]
        if n > 4:
            e24 = (sig % 10 == 0) and ((sig // 10) in e24set)
        else:
            e24 = sig in e24set
        return {"task_id": tid, "status": "valid", "band_count": n, "ohms_milliohm": ohms_m, "tolerance_bp": tbp, "tolerance_ppm": tbp * 100, "tempco_ppm_k": tempco, "e24_match": e24}

    def check_sewing_yardage(tid, d, u):
        allowed = {"usable_width_in", "pieces"}
        req = ("usable_width_in", "pieces")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = sorted(f for f in req if f not in d)
        if miss:
            return u.need(tid, miss)
        limit = u.int_in(d["usable_width_in"], 1, 120)
        if limit is None:
            return u.inv(tid, "bad_field")
        raw = d["pieces"]
        if not isinstance(raw, list):
            return u.inv(tid, "bad_payload")
        n = len(raw)
        if n < 1 or n > 20:
            return u.inv(tid, "bad_payload")
        pieces = []
        for p in raw:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_field")
            for k in p:
                if not isinstance(k, str) or k not in ("w", "h", "nap"):
                    return u.inv(tid, "bad_field")
            if not all(k in p for k in ("w", "h", "nap")):
                return u.inv(tid, "bad_field")
            w = u.int_in(p["w"], 1, 120)
            h = u.int_in(p["h"], 1, 120)
            if w is None or h is None or type(p["nap"]) is not bool:
                return u.inv(tid, "bad_field")
            pieces.append((w, h, p["nap"]))
        shelves = []
        for w, h, nap in pieces:
            placed = False
            orients = [(w, h)] if nap else [(w, h), (h, w)]
            for sh in shelves:
                pick = None
                for ow, oh in orients:
                    if sh[0] + ow <= limit and (pick is None or oh < pick[1]):
                        pick = (ow, oh)
                if pick is not None:
                    sh[0] = sh[0] + pick[0]
                    if pick[1] > sh[1]:
                        sh[1] = pick[1]
                    placed = True
                    break
            if not placed:
                pick = None
                for ow, oh in orients:
                    if ow <= limit and (pick is None or oh < pick[1]):
                        pick = (ow, oh)
                if pick is None:
                    return u.inv(tid, "piece_too_large")
                shelves.append([pick[0], pick[1]])
        linear_in = sum(sh[1] for sh in shelves)
        cut_eighths = (2 * linear_in + 8) // 9
        return {"task_id": tid, "status": "valid", "shelves": len(shelves), "linear_in": linear_in, "cut_eighths": cut_eighths}

    def check_shelf_sag(tid, d, u):
        allowed = {"span_in", "width_in", "thickness_16ths", "material", "load_type", "load_lbs"}
        req = ("span_in", "width_in", "thickness_16ths", "material", "load_type", "load_lbs")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = sorted(f for f in req if f not in d)
        if miss:
            return u.need(tid, miss)
        span = u.int_in(d["span_in"], 6, 120)
        width = u.int_in(d["width_in"], 1, 60)
        t16 = u.int_in(d["thickness_16ths"], 1, 64)
        load = u.int_in(d["load_lbs"], 1, 1000)
        if span is None or width is None or t16 is None or load is None:
            return u.inv(tid, "bad_field")
        moe_map = {"pine": 1200000, "plywood": 1500000, "oak": 1700000, "maple": 1800000}
        mat = d["material"]
        lt = d["load_type"]
        if not isinstance(mat, str) or mat not in moe_map:
            return u.inv(tid, "bad_field")
        if not isinstance(lt, str) or (lt != "uniform" and lt != "center"):
            return u.inv(tid, "bad_field")
        e = moe_map[mat]
        l3 = span ** 3
        t3 = t16 ** 3
        den = e * width * t3
        num = (640 if lt == "uniform" else 1024) * load * l3
        sag_ok = 600 * num <= span * den
        defl_uin = u.div_he(num * 1000000, den)
        allow_uin = u.div_he(span * 1000000, 600)
        return {"task_id": tid, "status": "valid", "moe_psi": e, "sag_ok": sag_ok, "deflection_uin": defl_uin, "allowed_uin": allow_uin}

    CHECK_FNS = {
        "ops-maker-rack-mount-patch-len": check_rack_patch_len,
        "ops-maker-resin-print-exposure": check_resin_exposure,
        "ops-maker-resistor-color-code": check_resistor_color,
        "ops-maker-sewing-yardage-cut": check_sewing_yardage,
        "ops-maker-shelf-sagulator-load": check_shelf_sag,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_smd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("code", "kind") if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        code = u.str_id(d.get("code"), 16)
        kind = u.str_id(d.get("kind"), 16)
        if code is None or kind is None:
            return u.inv(tid, "invalid_input")
        kind = kind.lower()
        if kind != "resistor" and kind != "capacitor":
            return u.inv(tid, "invalid_input")
        c = code.upper()
        if not c.isascii():
            return u.inv(tid, "invalid_input")
        tab = (100,102,105,107,110,113,115,118,121,124,127,130,133,137,140,143,147,150,154,158,162,165,169,174,178,182,187,191,196,200,205,210,215,221,226,232,237,243,249,255,261,267,274,280,287,294,301,309,316,324,332,340,348,357,365,374,383,392,402,412,422,432,442,453,464,475,487,499,511,523,536,549,562,576,590,604,619,634,649,665,681,698,715,732,750,768,787,806,825,845,866,887,909,931,953,976)
        fac = {"Z": 1, "Y": 10, "X": 100, "A": 1000, "B": 10000, "C": 100000, "D": 1000000, "E": 10000000, "F": 100000000}
        out = None
        if any(s in c for s in ("R", "K", "M")):
            for s in ("R", "K", "M"):
                if s in c:
                    if c.count(s) != 1:
                        return u.inv(tid, "invalid_input")
                    a, b = c.split(s)
                    if (a and not a.isdigit()) or (b and not b.isdigit()) or (not a and not b) or len(b) > 3:
                        return u.inv(tid, "invalid_input")
                    m = (int(a) if a else 0) * 1000 + int((b + "000")[:3])
                    out = m * (1 if s == "R" else (1000 if s == "K" else 1000000))
                    break
        elif len(c) == 3 and c[:2].isdigit() and c[2].isalpha():
            idx = int(c[:2])
            if not (1 <= idx <= 96) or c[2] not in fac:
                return u.inv(tid, "invalid_input")
            out = tab[idx - 1] * fac[c[2]]
        elif c.isdigit() and len(c) in (3, 4):
            out = int(c[:-1]) * (10 ** int(c[-1])) * 1000
        else:
            return u.inv(tid, "invalid_input")
        if out is None or out <= 0:
            return u.inv(tid, "invalid_input")
        key = "value_milli_ohms" if kind == "resistor" else "value_femtofarad"
        return {"task_id": tid, "status": "valid", key: out}

    def fn_check_mppt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("voc_mv", "isc_ma", "wp", "ns", "np", "tmin_c", "coeff_ppm", "vmax_mv", "vb_mv", "imax_ma", "fuse_ma")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        bounds = {
            "voc_mv": (1, 200000), "isc_ma": (1, 100000), "wp": (1, 100000),
            "ns": (1, 100), "np": (1, 100), "tmin_c": (-60, 60),
            "coeff_ppm": (-10000, 10000), "vmax_mv": (1000, 1000000),
            "vb_mv": (1000, 1000000), "imax_ma": (1, 1000000), "fuse_ma": (1, 1000000),
        }
        x = {}
        for k in req:
            lo, hi = bounds[k]
            z = u.int_in(d.get(k), lo, hi)
            if z is None:
                return u.inv(tid, "invalid_input")
            x[k] = z
        f = 1000000 + x["coeff_ppm"] * (25 - x["tmin_c"])
        if f <= 0:
            return u.inv(tid, "invalid_input")
        cold_array = u.div_he(x["voc_mv"] * f, 1000000) * x["ns"]
        v_ok = cold_array < x["vmax_mv"]
        watts = x["wp"] * x["ns"] * x["np"]
        a_ok = watts * 1000000 <= x["imax_ma"] * x["vb_mv"]
        cur = u.div_he(watts * 1000000, x["vb_mv"])
        need_fuse = (125 * x["isc_ma"] * x["np"] + 99) // 100
        f_ok = x["fuse_ma"] >= need_fuse
        return {"task_id": tid, "status": "valid", "cold_voc_array_mv": cold_array, "voltage_ok": v_ok, "array_w": watts, "array_current_ma": cur, "amp_ok": a_ok, "min_fuse_ma": need_fuse, "fuse_ok": f_ok, "profile_ok": v_ok and a_ok and f_ok}

    def fn_check_reflow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        if "liquidus_c" not in d:
            missing.append("liquidus_c")
        csv_mode = "readings_csv" in d
        json_mode = "readings" in d
        if not csv_mode and not json_mode:
            missing.extend(("readings", "readings_csv"))
        if missing:
            return u.need(tid, sorted(missing))
        liq = u.int_in(d.get("liquidus_c"), 100, 300)
        if liq is None:
            return u.inv(tid, "invalid_input")
        series = []
        if csv_mode:
            text = d.get("readings_csv")
            if not isinstance(text, str):
                return u.inv(tid, "invalid_input")
            table = u.parse_csv(text, ("time_s", "temp_c"), max_rows=50)
            if table is None:
                return u.inv(tid, "invalid_input")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "invalid_input")
                tv = u.csv_int(row[0], 0, 100000)
                cv = u.csv_int(row[1], -50, 400)
                if tv is None or cv is None:
                    return u.inv(tid, "invalid_input")
                series.append((tv, cv))
        else:
            arr = d.get("readings")
            if not isinstance(arr, list) or not (2 <= len(arr) <= 50):
                return u.inv(tid, "invalid_input")
            for row in arr:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                tv = u.int_in(row.get("time_s"), 0, 100000)
                cv = u.int_in(row.get("temp_c"), -50, 400)
                if tv is None or cv is None:
                    return u.inv(tid, "invalid_input")
                series.append((tv, cv))
        if len(series) < 2 or any(series[i][0] <= series[i - 1][0] for i in range(1, len(series))):
            return u.inv(tid, "invalid_input")
        ramp = 0
        for i in range(1, len(series)):
            dtime = series[i][0] - series[i - 1][0]
            dtemp = series[i][1] - series[i - 1][1]
            if dtemp > 0:
                v = u.div_he(dtemp * 1000, dtime)
                ramp = max(ramp, v)
        peak = max(x[1] for x in series)

        def cross_up(t):
            for i in range(1, len(series)):
                a, b = series[i - 1][1], series[i][1]
                if a < t <= b and b > a:
                    den = b - a
                    return u.div_he((series[i - 1][0] * den + (t - a) * (series[i][0] - series[i - 1][0])) * 1000, den)
            if series[0][1] >= t:
                return series[0][0] * 1000
            return None

        def cross_dn(t):
            ans = None
            for i in range(1, len(series)):
                a, b = series[i - 1][1], series[i][1]
                if a >= t > b and a > b:
                    den = a - b
                    ans = u.div_he((series[i - 1][0] * den + (a - t) * (series[i][0] - series[i - 1][0])) * 1000, den)
            return ans

        a150, a200 = cross_up(150), cross_up(200)
        soak_ms = a200 - a150 if a150 is not None and a200 is not None and a200 >= a150 else 0
        up_liq = cross_up(liq)
        if up_liq is None:
            tal_ms = 0
        else:
            down = cross_dn(liq)
            if down is None:
                down = series[-1][0] * 1000 if series[-1][1] >= liq else up_liq
            tal_ms = max(0, down - up_liq)
        soak = u.div_he(soak_ms, 1000)
        tal = u.div_he(tal_ms, 1000)
        r_ok = 500 <= ramp <= 3000
        s_ok = 60 <= soak <= 120
        t_ok = 45 <= tal <= 90
        p_ok = 235 <= peak <= 250
        return {"task_id": tid, "status": "valid", "ramp_mc_per_s": ramp, "soak_s": soak, "peak_c": peak, "tal_s": tal, "ramp_ok": r_ok, "soak_ok": s_ok, "tal_ok": t_ok, "peak_ok": p_ok, "profile_ok": r_ok and s_ok and t_ok and p_ok}

    def fn_check_speaker(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        keys = ("fs_chz", "qts_milli", "qes_milli", "vas_ml", "fb_chz", "box_w_mm", "box_h_mm", "box_d_mm", "panel_mm", "port_d_mm")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        lim = {"fs_chz": (1000, 200000), "qts_milli": (50, 700), "qes_milli": (50, 2000), "vas_ml": (100, 1000000), "fb_chz": (500, 200000), "box_w_mm": (50, 3000), "box_h_mm": (50, 3000), "box_d_mm": (50, 3000), "panel_mm": (1, 100), "port_d_mm": (5, 500)}
        x = {}
        for k in keys:
            a, b = lim[k]
            z = u.int_in(d.get(k), a, b)
            if z is None:
                return u.inv(tid, "invalid_input")
            x[k] = z
        w = x["box_w_mm"] - 2 * x["panel_mm"]
        h = x["box_h_mm"] - 2 * x["panel_mm"]
        dep = x["box_d_mm"] - 2 * x["panel_mm"]
        if min(w, h, dep) <= 0:
            return u.inv(tid, "invalid_input")
        ebp = u.div_he(x["fs_chz"] * 1000, x["qes_milli"])
        dd = 707 * 707 - x["qts_milli"] * x["qts_milli"]
        vbs = u.div_he(x["vas_ml"] * x["qts_milli"] * x["qts_milli"], dd) if dd > 0 else 0
        vbv = u.div_he(x["vas_ml"] * 20 * (x["qts_milli"] ** 3), 1000000000)
        iv = u.div_he(w * h * dep, 1000)
        pd = x["port_d_mm"]
        cc = 343000 * 343000
        n1 = cc * pd * pd * 113 * 10000
        d1 = 16 * 355 * x["fb_chz"] * x["fb_chz"] * (vbv if vbv > 0 else 1) * 1000
        raw = u.div_he(n1, d1) - u.div_he(183 * pd, 250)
        plen = raw if raw > 0 else 0
        bad = raw <= 0 or raw > dep
        return {"task_id": tid, "status": "valid", "ebp_centi": ebp, "sealed_preferred": ebp <= 5000, "vb_sealed_ml": vbs, "vb_vented_ml": vbv, "internal_w_mm": w, "internal_h_mm": h, "internal_d_mm": dep, "internal_volume_ml": iv, "port_len_mm": plen, "port_choked": bad, "port_ok": not bad}

    def fn_check_spool(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        lack = []
        if "queue" not in d:
            lack.append("queue")
        if "spools" not in d and "spools_csv" not in d:
            lack.extend(("spools", "spools_csv"))
        if lack:
            return u.need(tid, sorted(lack))
        stock = {}
        csv_mode = "spools_csv" in d
        if csv_mode:
            text = d.get("spools_csv")
            if not isinstance(text, str):
                return u.inv(tid, "invalid_input")
            table = u.parse_csv(text, ("material", "color", "gross_g", "tare_g", "active"), max_rows=50)
            if table is None:
                return u.inv(tid, "invalid_input")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "invalid_input")
                mat = u.str_id(row[0], 40)
                col = u.str_id(row[1], 40)
                gross = u.csv_int(row[2], 0, 100000)
                tare = u.csv_int(row[3], 0, 100000)
                active = u.csv_bool(row[4])
                if mat is None or col is None or gross is None or tare is None or active is None or gross < tare:
                    return u.inv(tid, "invalid_input")
                if active:
                    key = (mat, col)
                    stock[key] = stock.get(key, 0) + (gross - tare)
        else:
            arr = d.get("spools")
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "invalid_input")
            for row in arr:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                mat = u.str_id(row.get("material"), 40)
                col = u.str_id(row.get("color"), 40)
                gross = u.int_in(row.get("gross_g"), 0, 100000)
                tare = u.int_in(row.get("tare_g"), 0, 100000)
                active = row.get("active")
                if mat is None or col is None or gross is None or tare is None or type(active) is not bool or gross < tare:
                    return u.inv(tid, "invalid_input")
                if active:
                    key = (mat, col)
                    stock[key] = stock.get(key, 0) + (gross - tare)
        queue = d.get("queue")
        if not isinstance(queue, list) or len(queue) > 50:
            return u.inv(tid, "invalid_input")
        wanted = {}
        for row in queue:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            mat = u.str_id(row.get("material"), 40)
            col = u.str_id(row.get("color"), 40)
            grams = u.int_in(row.get("grams"), 0, 100000)
            if mat is None or col is None or grams is None:
                return u.inv(tid, "invalid_input")
            key = (mat, col)
            wanted[key] = wanted.get(key, 0) + grams
        total_net = sum(stock.values())
        total_req = sum(wanted.values())
        short = 0
        count = 0
        for key, need in wanted.items():
            gap = need - stock.get(key, 0)
            if gap > 0:
                short += gap
                count += 1
        return {"task_id": tid, "status": "valid", "total_net_g": total_net, "total_required_g": total_req, "shortfall_g": short, "shortfall_groups": count, "all_jobs_fit": short == 0}

    CHECK_FNS = {
        "ops-maker-smd-code-capacitor-lut": fn_check_smd,
        "ops-maker-solar-charge-mppt-size": fn_check_mppt,
        "ops-maker-soldering-reflow-curve": fn_check_reflow,
        "ops-maker-speaker-box-vb-port": fn_check_speaker,
        "ops-maker-spool-inventory-alert": fn_check_spool,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_svg(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD_PAYLOAD")
        if "svg" not in d or d["svg"] is None:
            return u.need(tid, ["svg"])
        text = d["svg"]
        if not isinstance(text, str):
            return u.inv(tid, "E_SVG_TYPE")
        doc = text.strip()
        if not doc or len(text) > 20000 or "<!--" in text or "<!" in text or "<?" in text:
            return u.inv(tid, "E_SVG_BAD")
        blocked = {"script", "foreignobject", "animate", "set", "animatetransform", "animatemotion", "handler", "iframe", "object", "embed", "style"}
        uri_keys = {"href", "src", "to", "from", "values", "data"}
        idx, limit, open_tags, saw_root, attrs = 0, len(doc), [], False, None
        while idx < limit:
            if doc[idx] != "<":
                if not open_tags and not doc[idx].isspace(): return u.inv(tid, "E_SVG_BAD")
                idx += 1; continue
            end, quote = idx + 1, ""
            while end < limit:
                ch = doc[end]
                if quote: quote = "" if ch == quote else quote
                elif ch == '"' or ch == "'": quote = ch
                elif ch == ">": break
                end += 1
            if end >= limit or quote: return u.inv(tid, "E_SVG_BAD")
            inner = doc[idx + 1:end].strip(); idx = end + 1
            if not inner: return u.inv(tid, "E_SVG_BAD")
            if inner[0] == "/":
                if not open_tags or open_tags[-1] != inner[1:].strip(): return u.inv(tid, "E_SVG_BAD")
                open_tags.pop(); continue
            empty_tag = inner[-1] == "/"
            if empty_tag: inner = inner[:-1].strip()
            m_tag = re.match(r"^([A-Za-z_][A-Za-z0-9_.:-]*)(?:\s+(.*))?$", inner, re.S)
            if not m_tag: return u.inv(tid, "E_SVG_BAD")
            tag, tail = m_tag.group(1), m_tag.group(2) or ""
            local = tag.rsplit(":", 1)[-1].lower()
            if not saw_root:
                if local != "svg": return u.inv(tid, "E_SVG_NO_ROOT")
                saw_root = True
            elif not open_tags: return u.inv(tid, "E_SVG_BAD")
            if local in blocked: return u.inv(tid, "E_SVG_SCRIPT")
            cur_attrs, off = {}, 0
            while off < len(tail):
                while off < len(tail) and tail[off].isspace(): off += 1
                if off >= len(tail): break
                m_attr = re.match(r"([A-Za-z_][A-Za-z0-9_.:-]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", tail[off:], re.S)
                if not m_attr: return u.inv(tid, "E_SVG_BAD")
                off += m_attr.end()
                k_raw, v_raw = m_attr.group(1), (m_attr.group(2) if m_attr.group(2) is not None else m_attr.group(3))
                k_loc = k_raw.rsplit(":", 1)[-1].lower()
                if k_loc.startswith("on"): return u.inv(tid, "E_SVG_EVENT")
                if k_loc == "srcdoc": return u.inv(tid, "E_SVG_SCRIPT")
                if k_loc in uri_keys and ("&" in v_raw or re.sub(r"[\x00-\x20]+", "", v_raw).lower().startswith(("javascript:", "vbscript:", "data:"))):
                    return u.inv(tid, "E_SVG_SCRIPT")
                cur_attrs[k_raw.lower()] = v_raw
            if attrs is None: attrs = cur_attrs
            if not empty_tag: open_tags.append(tag)
        if not saw_root or open_tags or attrs is None:
            return u.inv(tid, "E_SVG_BAD")
        vb = attrs.get("viewbox")
        if vb is None:
            return u.inv(tid, "E_SVG_NO_VIEWBOX")
        parts = [x for x in re.split(r"[\s,]+", vb.strip()) if x]
        if len(parts) != 4 or any(not re.fullmatch(r"[+-]?[0-9]+", x) for x in parts):
            return u.inv(tid, "E_SVG_VIEWBOX")
        vx, vy, vw, vh = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
        if vw <= 0 or vh <= 0:
            return u.inv(tid, "E_SVG_VIEWBOX")
        w, h = attrs.get("width"), attrs.get("height")
        if w is not None and h is not None:
            mw = re.fullmatch(r"\s*([0-9]+)(?:px)?\s*", w, re.I)
            mh = re.fullmatch(r"\s*([0-9]+)(?:px)?\s*", h, re.I)
            if not mw or not mh:
                return u.inv(tid, "E_SVG_SIZE")
            if int(mw.group(1)) * vh != int(mh.group(1)) * vw:
                return u.inv(tid, "E_SVG_SIZE_CONFLICT")
        elif w is not None or h is not None:
            if not re.fullmatch(r"\s*[0-9]+(?:px)?\s*", w if w is not None else h, re.I):
                return u.inv(tid, "E_SVG_SIZE")
        for sm in re.finditer(r"stroke-width\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", text, re.I):
            st = sm.group(1) if sm.group(1) is not None else (sm.group(2) if sm.group(2) is not None else sm.group(3))
            if not re.fullmatch(r"[0-9]+", st.strip()) or int(st) <= 0:
                return u.inv(tid, "E_SVG_STROKE")
        for sm in re.finditer(r"stroke-width\s*:\s*([^;\"'<>]+)", text, re.I):
            st = sm.group(1).strip()
            if not re.fullmatch(r"[0-9]+", st) or int(st) <= 0:
                return u.inv(tid, "E_SVG_STROKE")
        return {"task_id": tid, "status": "valid", "viewbox_min_x": vx, "viewbox_min_y": vy, "viewbox_width": vw, "viewbox_height": vh, "script_free": True, "event_handler_free": True, "size_consistent": True, "stroke_normalized": True}

    def fn_check_edl(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD_PAYLOAD")
        missing = [k for k in ("duration", "fps", "intervals") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)

        def tcf(s, fps):
            if not isinstance(s, str):
                return None
            m = re.fullmatch(r"([0-9]{2}):([0-9]{2}):([0-9]{2}):([0-9]{2})", s)
            if not m:
                return None
            hh, mm, ss, ff = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
            if hh > 23 or mm > 59 or ss > 59 or ff >= fps:
                return None
            return ((hh * 60 + mm) * 60 + ss) * fps + ff

        fps = u.int_in(d.get("fps"), 1, 120)
        if fps is None:
            return u.inv(tid, "E_EDL_FPS")
        dur = tcf(d.get("duration"), fps)
        if dur is None:
            return u.inv(tid, "E_EDL_TC")
        if dur <= 0:
            return u.inv(tid, "E_EDL_DURATION")
        ivs = d.get("intervals")
        if not isinstance(ivs, list) or not ivs or len(ivs) > 100:
            return u.inv(tid, "E_EDL_INTERVALS")
        prev_end = None
        keep = []
        cut_count = 0
        for it in ivs:
            if not isinstance(it, dict):
                return u.inv(tid, "E_EDL_INTERVALS")
            if "start" not in it or "end" not in it or "action" not in it:
                return u.inv(tid, "E_EDL_INTERVALS")
            act = it.get("action")
            if not isinstance(act, str) or act not in ("keep", "cut"):
                return u.inv(tid, "E_EDL_ACTION")
            st, et = it.get("start"), it.get("end")
            if not isinstance(st, str) or not isinstance(et, str):
                return u.inv(tid, "E_EDL_TC")
            sf, ef = tcf(st, fps), tcf(et, fps)
            if sf is None or ef is None or sf >= ef:
                return u.inv(tid, "E_EDL_TC")
            if ef > dur:
                return u.inv(tid, "E_EDL_BOUNDS")
            if prev_end is not None and sf < prev_end:
                return u.inv(tid, "E_EDL_OVERLAP")
            prev_end = ef
            if act == "keep":
                keep.append((sf, ef, st, et))
            else:
                cut_count += 1
        lines, clines = [], []
        for i, (sf, ef, st, et) in enumerate(keep, 1):
            lines.append(f"{i:03d}  AX       V     C        {st} {et}")
            a = (sf * 1000) // fps
            b = (ef * 1000) // fps
            clines.append(f"file 'source.mp4'\ninpoint {a // 1000}.{a % 1000:03d}\noutpoint {b // 1000}.{b % 1000:03d}")
        segs = [{"start_frame": sf, "end_frame": ef, "start_tc": st, "end_tc": et} for sf, ef, st, et in keep]
        return {"task_id": tid, "status": "valid", "duration_frames": dur, "keep_count": len(keep), "cut_count": cut_count, "keep_segments": segs, "edl": "\n".join(lines), "concat": "\n".join(clines)}

    CHECK_FNS = {"svg-icon-viewbox-lint": fn_check_svg, "video-edl-cutlist": fn_check_edl}

    _EDL_VALID_IVS = [
        {"start": "00:00:00:00", "end": "00:00:05:00", "action": "keep"},
        {"start": "00:00:10:00", "end": "00:00:15:00", "action": "cut"},
    ]

    _EDL_BAD_IVS = [
        {"start": "00:00:00:00", "end": "00:00:10:00", "action": "keep"},
        {"start": "00:00:05:00", "end": "00:00:08:00", "action": "cut"},
    ]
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
