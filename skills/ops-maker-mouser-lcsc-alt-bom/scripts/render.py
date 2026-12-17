#!/usr/bin/env python3
"""Deterministic renderer for ops-maker-mouser-lcsc-alt-bom."""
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
    def fn_render_bom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        missing = []
        if "boards" not in d:
            missing.append("boards")
        if "rows" not in d and "bom_csv" not in d:
            missing.append("rows")
        if missing:
            return u.need(tid, missing)
        boards = u.int_in(d.get("boards"), 1, 10000)
        if boards is None:
            return u.inv(tid, "boards")
        src = []
        rows_in = d.get("rows")
        if rows_in is not None:
            if not isinstance(rows_in, list) or not rows_in:
                return u.inv(tid, "rows")
            for r in rows_in:
                if not isinstance(r, dict):
                    return u.inv(tid, "rows")
                p = u.str_id(r.get("part"), cap=40)
                q = u.int_in(r.get("qty"), 0, 10000)
                s = u.int_in(r.get("spares"), 0, 1000)
                st = u.int_in(r.get("stock"), 0, 1000000)
                mq = u.int_in(r.get("moq"), 1, 100000)
                c = u.int_in(r.get("cents"), 1, 1000000)
                ok = r.get("ok")
                if None in (p, q, s, st, mq, c) or not isinstance(ok, bool):
                    return u.inv(tid, "rows")
                if ok:
                    src.append((p, q, s, st, mq, c))
        else:
            header = ("part", "qty", "spares", "stock", "moq", "cents", "ok")
            parsed = u.parse_csv(d.get("bom_csv"), header, max_rows=50)
            if parsed is None:
                return u.inv(tid, "csv")
            for row in parsed:
                if len(row) != 7:
                    return u.inv(tid, "csv")
                p = u.str_id(row[0], cap=40)
                q = u.csv_int(row[1], 0, 10000)
                s = u.csv_int(row[2], 0, 1000)
                st = u.csv_int(row[3], 0, 1000000)
                mq = u.csv_int(row[4], 1, 100000)
                c = u.csv_int(row[5], 1, 1000000)
                ok = u.csv_bool(row[6])
                if None in (p, q, s, st, mq, c, ok):
                    return u.inv(tid, "csv")
                if ok:
                    src.append((p, q, s, st, mq, c))
        if not src:
            return u.inv(tid, "rows")
        groups = {}
        for p, q, s, st, mq, c in src:
            groups.setdefault(p, []).append((q, s, st, mq, c))
        items = []
        total = 0
        for p in sorted(groups):
            best = None
            for q, s, st, mq, c in groups[p]:
                need = q * boards + s
                if mq <= need <= st:
                    key = (c, mq, need)
                    if best is None or key < best[0]:
                        best = (key, need, mq, c)
            if best is None:
                return u.inv(tid, "no_tier")
            _, need, mq, c = best
            line = need * c
            total += line
            items.append({"part": p, "needed": need, "tier_qty": mq, "unit_cents": c, "line_cents": line})
        return {"task_id": tid, "status": "valid", "boards": boards, "items": items, "total_cents": total}

    def fn_render_opamp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("topology", "target_gain_milli", "tol_bp", "rmin_ohm", "rmax_ohm")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        topo = u.str_id(d.get("topology"), cap=8)
        if topo not in ("noninv", "inv"):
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
            for m in base:
                v = m * fac
                if rmin <= v <= rmax:
                    vals.append(v)
        if not vals:
            return u.inv(tid, "no_pair")
        best = None
        for rg in vals:
            for rf in vals:
                a = 1000 * (rg + rf) if topo == "noninv" else 1000 * rf
                diff = abs(a - target * rg)
                if diff * 10000 > tol * rg * target:
                    continue
                better = False
                if best is None:
                    better = True
                else:
                    bd, brg, brf, _ = best
                    left = diff * brg
                    right = bd * rg
                    if left < right:
                        better = True
                    elif left == right:
                        st = rg + rf
                        bst = brg + brf
                        if st < bst or (st == bst and (rf < brf or (rf == brf and rg < brg))):
                            better = True
                if better:
                    best = (diff, rg, rf, a)
        if best is None:
            return u.inv(tid, "no_pair")
        diff, rg, rf, a = best
        return {"task_id": tid, "status": "valid", "topology": topo, "rg_ohm": rg, "rf_ohm": rf, "actual_gain_milli": u.div_he(a, rg), "error_bp": u.div_he(diff * 10000, rg * target)}

    def fn_render_osc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        if "routes" not in d:
            return u.need(tid, ["routes"])
        routes = d.get("routes")
        if not isinstance(routes, list) or not routes:
            return u.inv(tid, "routes")
        import re
        pat = re.compile(r"^/[A-Za-z0-9_.*?{}\[\]+\-]+(?:/[A-Za-z0-9_.*?{}\[\]+\-]+)*$")
        seen = set()
        out = []
        for r in routes:
            if not isinstance(r, dict):
                return u.inv(tid, "route")
            src = r.get("src")
            dst = r.get("dst")
            tags = u.str_id(r.get("tags"), cap=8)
            if not isinstance(src, str) or not isinstance(dst, str):
                return u.inv(tid, "path")
            if len(src) > 80 or len(dst) > 80 or not pat.match(src) or not pat.match(dst):
                return u.inv(tid, "path")
            if tags is None or not tags or any(ch not in "ifsb" for ch in tags):
                return u.inv(tid, "tags")
            if dst in seen:
                return u.inv(tid, "dup_dest")
            seen.add(dst)
            out.append({"src": src, "dst": dst, "tags": tags})
        out.sort(key=lambda x: (x["dst"], x["src"], x["tags"]))
        return {"task_id": tid, "status": "valid", "count": len(out), "routes": out}

    def fn_render_print(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("width_px", "height_px", "print_w_tenths", "print_h_tenths", "dpi_min", "bit_depth", "color_space", "profile")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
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
        if cs not in ("sRGB", "AdobeRGB"):
            return u.inv(tid, "color_space")
        prof = u.str_id(d.get("profile"), cap=20)
        if prof not in ("sRGB", "AdobeRGB"):
            return u.inv(tid, "profile")
        if cs != prof:
            return u.inv(tid, "profile")
        if bit_depth != 16:
            return u.inv(tid, "bit_depth")
        if width_px * ph != height_px * pw:
            return u.inv(tid, "aspect")
        if width_px * 10 < dpi_min * pw or height_px * 10 < dpi_min * ph:
            return u.inv(tid, "dpi")
        return {"task_id": tid, "status": "valid", "width_px": width_px, "height_px": height_px, "print_w_tenths": pw, "print_h_tenths": ph, "dpi_w": u.div_he(width_px * 10, pw), "dpi_h": u.div_he(height_px * 10, ph), "bit_depth": bit_depth, "color_space": cs}

    def fn_render_quilt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("piece_type", "finished_eighths", "grid_cols", "grid_rows", "wof_eighths")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        pt = u.str_id(d.get("piece_type"), cap=10)
        if pt not in ("square", "hst", "qst"):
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
        allow = 4 if pt == "square" else (7 if pt == "hst" else 10)
        mult = 1 if pt == "square" else (2 if pt == "hst" else 4)
        cut = fin + allow
        sq_per_strip = wof // cut
        if sq_per_strip < 1:
            return u.inv(tid, "wof_eighths")
        per_strip = sq_per_strip * mult
        needed = cols * rows * mult
        strips = (needed + per_strip - 1) // per_strip
        perimeter = 2 * (cols * fin + rows * fin)
        return {"task_id": tid, "status": "valid", "piece_type": pt, "cut_size_eighths": cut, "cut_size_thousandths": cut * 125, "units_needed": needed, "pieces_per_strip": per_strip, "strip_count": strips, "perimeter_eighths": perimeter, "binding_inches": u.div_he(perimeter, 8), "binding_milli_inches": perimeter * 125}

    RENDER_FNS = {
        "ops-maker-mouser-lcsc-alt-bom": fn_render_bom,
        "ops-maker-opamp-gain-e96-pair": fn_render_opamp,
        "ops-maker-osc-address-route-lint": fn_render_osc,
        "ops-maker-print-icc-softproof-qa": fn_render_print,
        "ops-maker-quilt-block-fabric-math": fn_render_quilt,
    }
    return RENDER_FNS


def _init_b1():
    def render_rack_patch_len(tid, d, u):
        allowed = {"switch_u", "patch_u", "tray_run_in", "slack_in", "port_pairs"}
        req = ("switch_u", "patch_u", "tray_run_in", "slack_in", "port_pairs")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "unknown_field")
        miss = sorted(f for f in req if f not in d)
        if miss:
            return u.need(tid, miss)
        vals = []
        for f, lo, hi in (("switch_u", 1, 48), ("patch_u", 1, 48), ("tray_run_in", 0, 120), ("slack_in", 0, 36), ("port_pairs", 1, 48)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals.append(v)
        su, pu, tray, slack, pairs = vals
        gap = abs(su - pu)
        quarters = gap * 7 + (tray + slack) * 4
        required_ft = (quarters + 47) // 48
        if required_ft < 1:
            required_ft = 1
        if required_ft > 10:
            return u.inv(tid, "span_too_long")
        cord_ft = 10
        for s in (1, 2, 3, 5, 7, 10):
            if s >= required_ft:
                cord_ft = s
                break
        return {"task_id": tid, "status": "valid", "u_gap": gap, "distance_quarters_in": quarters, "required_ft": required_ft, "cord_ft": cord_ft, "port_pairs": pairs, "total_cord_ft": cord_ft * pairs}

    def render_resin_exposure(tid, d, u):
        allowed = {"height_mm", "layer_um", "exposure_ms", "lift_ms", "retract_ms", "base_layers", "base_exposure_ms", "resin_ml", "price_cents_per_l"}
        req = ("height_mm", "layer_um", "exposure_ms", "lift_ms", "retract_ms", "base_layers", "base_exposure_ms", "resin_ml", "price_cents_per_l")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "unknown_field")
        miss = sorted(f for f in req if f not in d)
        if miss:
            return u.need(tid, miss)
        bounds = (("height_mm", 1, 1000), ("layer_um", 10, 500), ("exposure_ms", 100, 120000), ("lift_ms", 100, 60000), ("retract_ms", 100, 60000), ("base_layers", 0, 20), ("base_exposure_ms", 100, 600000), ("resin_ml", 0, 5000), ("price_cents_per_l", 1, 100000))
        vals = []
        for f, lo, hi in bounds:
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals.append(v)
        h, lum, exp, lift, ret, bl, bexp, ml, price = vals
        layers = (h * 1000 + lum - 1) // lum
        if layers < 1:
            layers = 1
        eb = bl if bl < layers else layers
        reg = exp + lift + ret
        base = bexp + lift + ret
        total_ms = (layers - eb) * reg + eb * base
        eta_seconds = (total_ms + 999) // 1000
        cost_cents = u.div_he(ml * price, 1000)
        return {"task_id": tid, "status": "valid", "layers": layers, "base_layers_used": eb, "eta_ms": total_ms, "eta_seconds": eta_seconds, "cost_cents": cost_cents}

    def render_resistor_color(tid, d, u):
        allowed = {"bands"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "unknown_field")
        if "bands" not in d:
            return u.need(tid, ["bands"])
        c = d["bands"]
        if not isinstance(c, list) or len(c) not in (4, 5, 6):
            return u.inv(tid, "bad_field")
        if any(not isinstance(x, str) for x in c):
            return u.inv(tid, "bad_field")
        dig = {"black": 0, "brown": 1, "red": 2, "orange": 3, "yellow": 4, "green": 5, "blue": 6, "violet": 7, "grey": 8, "white": 9}
        mult = {"black": 0, "brown": 1, "red": 2, "orange": 3, "yellow": 4, "green": 5, "blue": 6, "violet": 7, "grey": 8, "white": 9, "gold": -1, "silver": -2}
        tol = {"brown": 100, "red": 200, "green": 50, "blue": 25, "violet": 10, "grey": 5, "gold": 500, "silver": 1000}
        temp = {"brown": 100, "red": 50, "orange": 15, "yellow": 25, "green": 20, "blue": 10, "violet": 5, "grey": 1}
        e24set = {10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91}
        if c[0] == "black" or c[0] not in dig or c[1] not in dig:
            return u.inv(tid, "bad_field")
        if len(c) >= 5:
            if c[2] not in dig:
                return u.inv(tid, "bad_field")
            sig = dig[c[0]] * 100 + dig[c[1]] * 10 + dig[c[2]]
            mc, tc_c = c[3], c[4]
        else:
            sig = dig[c[0]] * 10 + dig[c[1]]
            mc, tc_c = c[2], c[3]
        if mc not in mult or tc_c not in tol:
            return u.inv(tid, "bad_field")
        if len(c) == 6:
            t6 = c[5]
            if t6 not in temp:
                return u.inv(tid, "bad_field")
            tempco = temp[t6]
        else:
            tempco = 0
        ohms_m = sig * (10 ** (mult[mc] + 3))
        tbp = tol[tc_c]
        if len(c) >= 5:
            e24 = (sig % 10 == 0) and ((sig // 10) in e24set)
        else:
            e24 = sig in e24set
        return {"task_id": tid, "status": "valid", "band_count": len(c), "ohms_milliohm": ohms_m, "tolerance_bp": tbp, "tolerance_ppm": tbp * 100, "tempco_ppm_k": tempco, "e24_match": e24}

    def render_sewing_yardage(tid, d, u):
        allowed = {"usable_width_in", "pieces"}
        req = ("usable_width_in", "pieces")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "unknown_field")
        miss = sorted(f for f in req if f not in d)
        if miss:
            return u.need(tid, miss)
        width = u.int_in(d["usable_width_in"], 1, 120)
        if width is None:
            return u.inv(tid, "bad_field")
        raw = d["pieces"]
        if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 20:
            return u.inv(tid, "bad_payload")
        pieces = []
        for p in raw:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_field")
            if any(not isinstance(k, str) or k not in ("w", "h", "nap") for k in p):
                return u.inv(tid, "bad_field")
            if "w" not in p or "h" not in p or "nap" not in p:
                return u.inv(tid, "bad_field")
            w = u.int_in(p["w"], 1, 120)
            h = u.int_in(p["h"], 1, 120)
            if w is None or h is None or type(p["nap"]) is not bool:
                return u.inv(tid, "bad_field")
            pieces.append((w, h, p["nap"]))
        shelves = []
        for w, h, nap in pieces:
            placed = False
            allowed_orients = [(w, h)] if nap else [(w, h), (h, w)]
            for sh in shelves:
                best = None
                for ow, oh in allowed_orients:
                    if sh[0] + ow <= width:
                        if best is None or oh < best[1]:
                            best = (ow, oh)
                if best is not None:
                    sh[0] += best[0]
                    if best[1] > sh[1]:
                        sh[1] = best[1]
                    placed = True
                    break
            if not placed:
                best = None
                for ow, oh in allowed_orients:
                    if ow <= width:
                        if best is None or oh < best[1]:
                            best = (ow, oh)
                if best is None:
                    return u.inv(tid, "piece_too_large")
                shelves.append([best[0], best[1]])
        linear_in = sum(sh[1] for sh in shelves)
        cut_eighths = (2 * linear_in + 8) // 9
        return {"task_id": tid, "status": "valid", "shelves": len(shelves), "linear_in": linear_in, "cut_eighths": cut_eighths}

    def render_shelf_sag(tid, d, u):
        allowed = {"span_in", "width_in", "thickness_16ths", "material", "load_type", "load_lbs"}
        req = ("span_in", "width_in", "thickness_16ths", "material", "load_type", "load_lbs")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "unknown_field")
        miss = sorted(f for f in req if f not in d)
        if miss:
            return u.need(tid, miss)
        vals = []
        for f, lo, hi in (("span_in", 6, 120), ("width_in", 1, 60), ("thickness_16ths", 1, 64), ("load_lbs", 1, 1000)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals.append(v)
        span, width, t16, load = vals
        mat = d["material"]
        lt = d["load_type"]
        moe_map = {"pine": 1200000, "plywood": 1500000, "oak": 1700000, "maple": 1800000}
        if not isinstance(mat, str) or mat not in moe_map:
            return u.inv(tid, "bad_field")
        if not isinstance(lt, str) or lt not in ("uniform", "center"):
            return u.inv(tid, "bad_field")
        e = moe_map[mat]
        l3 = span * span * span
        t3 = t16 * t16 * t16
        den = e * width * t3
        if lt == "uniform":
            num = 640 * load * l3
        else:
            num = 1024 * load * l3
        sag_ok = (600 * num) <= (span * den)
        defl_uin = u.div_he(num * 1000000, den)
        allow_uin = u.div_he(span * 1000000, 600)
        return {"task_id": tid, "status": "valid", "moe_psi": e, "sag_ok": sag_ok, "deflection_uin": defl_uin, "allowed_uin": allow_uin}

    RENDER_FNS = {
        "ops-maker-rack-mount-patch-len": render_rack_patch_len,
        "ops-maker-resin-print-exposure": render_resin_exposure,
        "ops-maker-resistor-color-code": render_resistor_color,
        "ops-maker-sewing-yardage-cut": render_sewing_yardage,
        "ops-maker-shelf-sagulator-load": render_shelf_sag,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_smd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("code", "kind") if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        code = u.str_id(d.get("code"), 16)
        kind = u.str_id(d.get("kind"), 16)
        if code is None or kind is None:
            return u.inv(tid, "invalid_input")
        kind = kind.lower()
        if kind not in ("resistor", "capacitor"):
            return u.inv(tid, "invalid_input")
        c = code.upper()
        if not c.isascii():
            return u.inv(tid, "invalid_input")
        vals = (100,102,105,107,110,113,115,118,121,124,127,130,133,137,140,143,147,150,154,158,162,165,169,174,178,182,187,191,196,200,205,210,215,221,226,232,237,243,249,255,261,267,274,280,287,294,301,309,316,324,332,340,348,357,365,374,383,392,402,412,422,432,442,453,464,475,487,499,511,523,536,549,562,576,590,604,619,634,649,665,681,698,715,732,750,768,787,806,825,845,866,887,909,931,953,976)
        mult = {"Z": 1, "Y": 10, "X": 100, "A": 1000, "B": 10000, "C": 100000, "D": 1000000, "E": 10000000, "F": 100000000}
        val = None
        for sep in ("R", "K", "M"):
            if sep in c:
                if c.count(sep) != 1:
                    return u.inv(tid, "invalid_input")
                left, right = c.split(sep)
                if (left and not left.isdigit()) or (right and not right.isdigit()):
                    return u.inv(tid, "invalid_input")
                if (left == "" and right == "") or len(right) > 3:
                    return u.inv(tid, "invalid_input")
                base = (int(left) if left else 0) * 1000 + int((right + "000")[:3])
                factor = 1 if sep == "R" else (1000 if sep == "K" else 1000000)
                val = base * factor
                break
        if val is None:
            if len(c) == 3 and c[:2].isdigit() and c[2].isalpha():
                idx = int(c[:2])
                if idx < 1 or idx > 96 or c[2] not in mult:
                    return u.inv(tid, "invalid_input")
                val = vals[idx - 1] * mult[c[2]]
            elif c.isdigit() and len(c) in (3, 4):
                sig = int(c[:2]) if len(c) == 3 else int(c[:3])
                exp = int(c[-1])
                val = sig * (10 ** exp) * 1000
            else:
                return u.inv(tid, "invalid_input")
        if val <= 0:
            return u.inv(tid, "invalid_input")
        if kind == "resistor":
            return {"task_id": tid, "status": "valid", "value_milli_ohms": val}
        return {"task_id": tid, "status": "valid", "value_femtofarad": val}

    def fn_render_mppt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        names = ("voc_mv", "isc_ma", "wp", "ns", "np", "tmin_c", "coeff_ppm", "vmax_mv", "vb_mv", "imax_ma", "fuse_ma")
        missing = [k for k in names if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        v = {}
        lows = {"voc_mv": 1, "isc_ma": 1, "wp": 1, "ns": 1, "np": 1, "tmin_c": -60, "coeff_ppm": -10000, "vmax_mv": 1000, "vb_mv": 1000, "imax_ma": 1, "fuse_ma": 1}
        highs = {"voc_mv": 200000, "isc_ma": 100000, "wp": 100000, "ns": 100, "np": 100, "tmin_c": 60, "coeff_ppm": 10000, "vmax_mv": 1000000, "vb_mv": 1000000, "imax_ma": 1000000, "fuse_ma": 1000000}
        for k in names:
            x = u.int_in(d.get(k), lows[k], highs[k])
            if x is None:
                return u.inv(tid, "invalid_input")
            v[k] = x
        factor = 1000000 + v["coeff_ppm"] * (25 - v["tmin_c"])
        if factor <= 0:
            return u.inv(tid, "invalid_input")
        cold_panel = u.div_he(v["voc_mv"] * factor, 1000000)
        cold_array = cold_panel * v["ns"]
        voltage_ok = cold_array < v["vmax_mv"]
        array_w = v["wp"] * v["ns"] * v["np"]
        amp_ok = array_w * 1000000 <= v["imax_ma"] * v["vb_mv"]
        current_ma = u.div_he(array_w * 1000000, v["vb_mv"])
        array_isc = v["isc_ma"] * v["np"]
        min_fuse = (125 * array_isc + 99) // 100
        fuse_ok = v["fuse_ma"] >= min_fuse
        return {"task_id": tid, "status": "valid", "cold_voc_array_mv": cold_array, "voltage_ok": voltage_ok, "array_w": array_w, "array_current_ma": current_ma, "amp_ok": amp_ok, "min_fuse_ma": min_fuse, "fuse_ok": fuse_ok, "profile_ok": voltage_ok and amp_ok and fuse_ok}

    def fn_render_reflow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("liquidus_c",) if k not in d]
        has_csv = "readings_csv" in d
        has_json = "readings" in d
        if not has_csv and not has_json:
            miss.extend(("readings", "readings_csv"))
        if miss:
            return u.need(tid, sorted(miss))
        liquidus = u.int_in(d.get("liquidus_c"), 100, 300)
        if liquidus is None:
            return u.inv(tid, "invalid_input")
        pts = []
        if has_csv:
            raw = d.get("readings_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("time_s", "temp_c"), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_input")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 2:
                    return u.inv(tid, "invalid_input")
                t0 = u.csv_int(r[0], 0, 100000)
                c0 = u.csv_int(r[1], -50, 400)
                if t0 is None or c0 is None:
                    return u.inv(tid, "invalid_input")
                pts.append((t0, c0))
        else:
            raw = d.get("readings")
            if not isinstance(raw, list) or len(raw) < 2 or len(raw) > 50:
                return u.inv(tid, "invalid_input")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                t0 = u.int_in(item.get("time_s"), 0, 100000)
                c0 = u.int_in(item.get("temp_c"), -50, 400)
                if t0 is None or c0 is None:
                    return u.inv(tid, "invalid_input")
                pts.append((t0, c0))
        if len(pts) < 2:
            return u.inv(tid, "invalid_input")
        for i in range(1, len(pts)):
            if pts[i][0] <= pts[i - 1][0]:
                return u.inv(tid, "invalid_input")
        max_ramp = 0
        for i in range(1, len(pts)):
            dt = pts[i][0] - pts[i - 1][0]
            dc = pts[i][1] - pts[i - 1][1]
            if dc > 0:
                rr = u.div_he(dc * 1000, dt)
                if rr > max_ramp:
                    max_ramp = rr
        peak = max(p[1] for p in pts)

        def up_ms(thr):
            for i in range(1, len(pts)):
                a, b = pts[i - 1][1], pts[i][1]
                if a < thr <= b and b > a:
                    den = b - a
                    return u.div_he((pts[i - 1][0] * den + (thr - a) * (pts[i][0] - pts[i - 1][0])) * 1000, den)
            if pts[0][1] >= thr:
                return pts[0][0] * 1000
            return None

        def down_ms(thr):
            res = None
            for i in range(1, len(pts)):
                a, b = pts[i - 1][1], pts[i][1]
                if a >= thr > b and a > b:
                    den = a - b
                    res = u.div_he((pts[i - 1][0] * den + (a - thr) * (pts[i][0] - pts[i - 1][0])) * 1000, den)
            return res

        u150, u200 = up_ms(150), up_ms(200)
        soak_ms = u200 - u150 if u150 is not None and u200 is not None and u200 >= u150 else 0
        up_liq = up_ms(liquidus)
        if up_liq is None:
            tal_ms = 0
        else:
            dn = down_ms(liquidus)
            if dn is None:
                dn = pts[-1][0] * 1000 if pts[-1][1] >= liquidus else up_liq
            tal_ms = max(0, dn - up_liq)
        soak_s = u.div_he(soak_ms, 1000)
        tal_s = u.div_he(tal_ms, 1000)
        ramp_ok = 500 <= max_ramp <= 3000
        soak_ok = 60 <= soak_s <= 120
        tal_ok = 45 <= tal_s <= 90
        peak_ok = 235 <= peak <= 250
        return {"task_id": tid, "status": "valid", "ramp_mc_per_s": max_ramp, "soak_s": soak_s, "peak_c": peak, "tal_s": tal_s, "ramp_ok": ramp_ok, "soak_ok": soak_ok, "tal_ok": tal_ok, "peak_ok": peak_ok, "profile_ok": ramp_ok and soak_ok and tal_ok and peak_ok}

    def fn_render_speaker(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("fs_chz", "qts_milli", "qes_milli", "vas_ml", "fb_chz", "box_w_mm", "box_h_mm", "box_d_mm", "panel_mm", "port_d_mm")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        bounds = {"fs_chz": (1000, 200000), "qts_milli": (50, 700), "qes_milli": (50, 2000), "vas_ml": (100, 1000000), "fb_chz": (500, 200000), "box_w_mm": (50, 3000), "box_h_mm": (50, 3000), "box_d_mm": (50, 3000), "panel_mm": (1, 100), "port_d_mm": (5, 500)}
        v = {}
        for k in req:
            lo, hi = bounds[k]
            x = u.int_in(d.get(k), lo, hi)
            if x is None:
                return u.inv(tid, "invalid_input")
            v[k] = x
        iw = v["box_w_mm"] - 2 * v["panel_mm"]
        ih = v["box_h_mm"] - 2 * v["panel_mm"]
        idp = v["box_d_mm"] - 2 * v["panel_mm"]
        if iw <= 0 or ih <= 0 or idp <= 0:
            return u.inv(tid, "invalid_input")
        ebp = u.div_he(v["fs_chz"] * 1000, v["qes_milli"])
        den = 707 * 707 - v["qts_milli"] * v["qts_milli"]
        vb_s = u.div_he(v["vas_ml"] * v["qts_milli"] * v["qts_milli"], den) if den > 0 else 0
        vb_v = u.div_he(v["vas_ml"] * 20 * (v["qts_milli"] ** 3), 1000 ** 3)
        vol = u.div_he(iw * ih * idp, 1000)
        dport = v["port_d_mm"]
        c = 343000
        num = c * c * dport * dport * 113 * 10000
        denp = 16 * 355 * v["fb_chz"] * v["fb_chz"] * max(vb_v, 1) * 1000
        l1 = u.div_he(num, denp)
        lv = l1 - u.div_he(183 * dport, 250)
        port_len = max(0, lv)
        choked = lv <= 0 or lv > idp
        return {"task_id": tid, "status": "valid", "ebp_centi": ebp, "sealed_preferred": ebp <= 5000, "vb_sealed_ml": vb_s, "vb_vented_ml": vb_v, "internal_w_mm": iw, "internal_h_mm": ih, "internal_d_mm": idp, "internal_volume_ml": vol, "port_len_mm": port_len, "port_choked": choked, "port_ok": not choked}

    def fn_render_spool(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        if "queue" not in d:
            missing.append("queue")
        if "spools" not in d and "spools_csv" not in d:
            missing.extend(("spools", "spools_csv"))
        if missing:
            return u.need(tid, sorted(missing))
        avail = {}
        use_csv = "spools_csv" in d
        if use_csv:
            raw = d.get("spools_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("material", "color", "gross_g", "tare_g", "active"), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_input")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "invalid_input")
                mat = u.str_id(r[0], 40)
                col = u.str_id(r[1], 40)
                gross = u.csv_int(r[2], 0, 100000)
                tare = u.csv_int(r[3], 0, 100000)
                active = u.csv_bool(r[4])
                if mat is None or col is None or gross is None or tare is None or active is None or gross < tare:
                    return u.inv(tid, "invalid_input")
                if active:
                    key = (mat, col)
                    avail[key] = avail.get(key, 0) + (gross - tare)
        else:
            raw = d.get("spools")
            if not isinstance(raw, list) or len(raw) > 50:
                return u.inv(tid, "invalid_input")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                mat = u.str_id(item.get("material"), 40)
                col = u.str_id(item.get("color"), 40)
                gross = u.int_in(item.get("gross_g"), 0, 100000)
                tare = u.int_in(item.get("tare_g"), 0, 100000)
                active = item.get("active")
                if mat is None or col is None or gross is None or tare is None or type(active) is not bool or gross < tare:
                    return u.inv(tid, "invalid_input")
                if active:
                    key = (mat, col)
                    avail[key] = avail.get(key, 0) + (gross - tare)
        queue = d.get("queue")
        if not isinstance(queue, list) or len(queue) > 50:
            return u.inv(tid, "invalid_input")
        demand = {}
        for job in queue:
            if not isinstance(job, dict):
                return u.inv(tid, "invalid_input")
            mat = u.str_id(job.get("material"), 40)
            col = u.str_id(job.get("color"), 40)
            grams = u.int_in(job.get("grams"), 0, 100000)
            if mat is None or col is None or grams is None:
                return u.inv(tid, "invalid_input")
            key = (mat, col)
            demand[key] = demand.get(key, 0) + grams
        total_net = sum(avail.values())
        total_req = sum(demand.values())
        shortfall = 0
        groups = 0
        for key, need in demand.items():
            gap = need - avail.get(key, 0)
            if gap > 0:
                shortfall += gap
                groups += 1
        return {"task_id": tid, "status": "valid", "total_net_g": total_net, "total_required_g": total_req, "shortfall_g": shortfall, "shortfall_groups": groups, "all_jobs_fit": shortfall == 0}

    RENDER_FNS = {
        "ops-maker-smd-code-capacitor-lut": fn_render_smd,
        "ops-maker-solar-charge-mppt-size": fn_render_mppt,
        "ops-maker-soldering-reflow-curve": fn_render_reflow,
        "ops-maker-speaker-box-vb-port": fn_render_speaker,
        "ops-maker-spool-inventory-alert": fn_render_spool,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_svg(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD_PAYLOAD")
        if "svg" not in d or d["svg"] is None:
            return u.need(tid, ["svg"])
        s = d["svg"]
        if not isinstance(s, str):
            return u.inv(tid, "E_SVG_TYPE")
        s_str = s.strip()
        if not s_str or len(s) > 20000 or "<!--" in s or "<!" in s or "<?" in s:
            return u.inv(tid, "E_SVG_BAD")
        bad_tags = {"script", "foreignobject", "animate", "set", "animatetransform", "animatemotion", "handler", "iframe", "object", "embed", "style"}
        uri_attrs = {"href", "src", "to", "from", "values", "data"}
        i, n, stack, root_seen, attrs = 0, len(s_str), [], False, None
        while i < n:
            if s_str[i] != "<":
                if not stack and s_str[i].strip(): return u.inv(tid, "E_SVG_BAD")
                i += 1; continue
            j, q = i + 1, None
            while j < n:
                ch = s_str[j]
                if q: q = None if ch == q else q
                elif ch in ('"', "'"): q = ch
                elif ch == ">": break
                j += 1
            if j >= n or q is not None: return u.inv(tid, "E_SVG_BAD")
            body = s_str[i + 1:j].strip(); i = j + 1
            if not body: return u.inv(tid, "E_SVG_BAD")
            if body.startswith("/"):
                if not stack or stack[-1] != body[1:].strip(): return u.inv(tid, "E_SVG_BAD")
                stack.pop(); continue
            self_close = body.endswith("/")
            if self_close: body = body[:-1].strip()
            tm = re.match(r"^([A-Za-z_][A-Za-z0-9_.:-]*)(?:\s+(.*))?$", body, re.S)
            if not tm: return u.inv(tid, "E_SVG_BAD")
            tname, rest = tm.group(1), tm.group(2) or ""
            lname = tname.rsplit(":", 1)[-1].lower()
            if not root_seen:
                if lname != "svg": return u.inv(tid, "E_SVG_NO_ROOT")
                root_seen = True
            elif not stack: return u.inv(tid, "E_SVG_BAD")
            if lname in bad_tags: return u.inv(tid, "E_SVG_SCRIPT")
            el_attrs, pos = {}, 0
            while pos < len(rest):
                while pos < len(rest) and rest[pos].isspace(): pos += 1
                if pos >= len(rest): break
                am = re.match(r"([A-Za-z_][A-Za-z0-9_.:-]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", rest[pos:], re.S)
                if not am: return u.inv(tid, "E_SVG_BAD")
                pos += am.end()
                aname, aval = am.group(1), (am.group(2) if am.group(2) is not None else am.group(3))
                alocal = aname.rsplit(":", 1)[-1].lower()
                if alocal.startswith("on"): return u.inv(tid, "E_SVG_EVENT")
                if alocal == "srcdoc": return u.inv(tid, "E_SVG_SCRIPT")
                if alocal in uri_attrs and ("&" in aval or re.sub(r"[\x00-\x20]+", "", aval).lower().startswith(("javascript:", "vbscript:", "data:"))):
                    return u.inv(tid, "E_SVG_SCRIPT")
                el_attrs[aname.lower()] = aval
            if attrs is None: attrs = el_attrs
            if not self_close: stack.append(tname)
        if not root_seen or stack or attrs is None:
            return u.inv(tid, "E_SVG_BAD")
        vb = attrs.get("viewbox")
        if vb is None:
            return u.inv(tid, "E_SVG_NO_VIEWBOX")
        t = [x for x in re.split(r"[\s,]+", vb.strip()) if x]
        if len(t) != 4 or any(not re.fullmatch(r"[+-]?[0-9]+", x) for x in t):
            return u.inv(tid, "E_SVG_VIEWBOX")
        vx, vy, vw, vh = [int(x) for x in t]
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
        for sm in re.finditer(r"stroke-width\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", s, re.I):
            st = sm.group(1) if sm.group(1) is not None else (sm.group(2) if sm.group(2) is not None else sm.group(3))
            if not re.fullmatch(r"[0-9]+", st.strip()) or int(st) <= 0:
                return u.inv(tid, "E_SVG_STROKE")
        for sm in re.finditer(r"stroke-width\s*:\s*([^;\"'<>]+)", s, re.I):
            st = sm.group(1).strip()
            if not re.fullmatch(r"[0-9]+", st) or int(st) <= 0:
                return u.inv(tid, "E_SVG_STROKE")
        return {"task_id": tid, "status": "valid", "viewbox_min_x": vx, "viewbox_min_y": vy, "viewbox_width": vw, "viewbox_height": vh, "script_free": True, "event_handler_free": True, "size_consistent": True, "stroke_normalized": True}

    def fn_render_edl(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD_PAYLOAD")
        missing = [k for k in ("duration", "fps", "intervals") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)

        def p_tc(s, fps):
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
        dur = p_tc(d.get("duration"), fps)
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
            sf, ef = p_tc(st, fps), p_tc(et, fps)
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

    RENDER_FNS = {"svg-icon-viewbox-lint": fn_render_svg, "video-edl-cutlist": fn_render_edl}

    _EDL_VALID_IVS = [
        {"start": "00:00:00:00", "end": "00:00:05:00", "action": "keep"},
        {"start": "00:00:10:00", "end": "00:00:15:00", "action": "cut"},
    ]

    _EDL_BAD_IVS = [
        {"start": "00:00:00:00", "end": "00:00:10:00", "action": "keep"},
        {"start": "00:00:05:00", "end": "00:00:08:00", "action": "cut"},
    ]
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
