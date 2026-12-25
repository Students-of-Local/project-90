#!/usr/bin/env python3
"""Deterministic renderer for font-license-audit."""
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
        raise ZeroDivisionError("division by zero")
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
  "cx-rss-atom-feed-schema-lint": "cx-rss-atom-feed-schema-lint",
  "cx-sitemap-xml-50k-lint": "cx-sitemap-xml-50k-lint",
  "font-license-audit": "font-license-audit",
  "gcode-header-audit": "gcode-header-audit",
  "onet-8513-record-operating-data-results-surveillance": "onet-8513-record-operating-data-results-surveillance",
  "onet-929-record-operational-data-personnel-attendance": "onet-929-record-operational-data-personnel-attendance",
  "ops-maker-color-ramp-oklch-steps": "ops-maker-color-ramp-oklch-steps",
  "ops-maker-dmx-universe-channel": "ops-maker-dmx-universe-channel",
  "ops-maker-dolly-focal-hyperfocal": "ops-maker-dolly-focal-hyperfocal",
  "ops-maker-enclosure-standoff-xy": "ops-maker-enclosure-standoff-xy",
  "ops-maker-epoxy-resin-pour-vol": "ops-maker-epoxy-resin-pour-vol",
  "ops-maker-stained-glass-foil-len": "ops-maker-stained-glass-foil-len",
  "ops-maker-stepper-vref-tmc-calc": "ops-maker-stepper-vref-tmc-calc",
  "ops-maker-stl-manifold-bounds": "ops-maker-stl-manifold-bounds",
  "ops-maker-stl-unit-scale-check": "ops-maker-stl-unit-scale-check",
  "ops-maker-svg-laser-color-layers": "ops-maker-svg-laser-color-layers",
  "sec-tgi-router-args-lint": "sec-tgi-router-args-lint",
  "sec-thinking-tag-strip-audit": "sec-thinking-tag-strip-audit",
  "srt-subtitle-clean": "srt-subtitle-clean",
  "subtitle-cps-vtt-convert": "subtitle-cps-vtt-convert"
}
REQ_FIELDS = {
  "cx-rss-atom-feed-schema-lint": [
    "feed_raw"
  ],
  "cx-sitemap-xml-50k-lint": [
    "sitemap_raw",
    "declared_total"
  ],
  "font-license-audit": [
    "fonts_raw"
  ],
  "gcode-header-audit": [
    "gcode_raw",
    "material"
  ],
  "onet-8513-record-operating-data-results-surveillance": [
    "tests_n",
    "pass_cnt",
    "alerts_n"
  ],
  "onet-929-record-operational-data-personnel-attendance": [
    "staff_n",
    "present_n",
    "meters_ok"
  ],
  "ops-maker-color-ramp-oklch-steps": [
    "steps_n",
    "clipped_n",
    "min_l_bps"
  ],
  "ops-maker-dmx-universe-channel": [
    "patch_raw"
  ],
  "ops-maker-dolly-focal-hyperfocal": [
    "focal_mm",
    "fstop_x10",
    "coc_um"
  ],
  "ops-maker-enclosure-standoff-xy": [
    "holes_n",
    "min_clr_um",
    "screw_um"
  ],
  "ops-maker-epoxy-resin-pour-vol": [
    "vol_ml",
    "ratio_a",
    "ratio_b"
  ],
  "ops-maker-stained-glass-foil-len": [
    "pieces_n",
    "perim_mm",
    "waste_bps"
  ],
  "ops-maker-stepper-vref-tmc-calc": [
    "irms_ma",
    "rsense_mo",
    "scale_bps"
  ],
  "ops-maker-stl-manifold-bounds": [
    "tris_n",
    "open_edges",
    "nonman_e"
  ],
  "ops-maker-stl-unit-scale-check": [
    "dim_x_mm",
    "dim_y_mm",
    "plate_mm"
  ],
  "ops-maker-svg-laser-color-layers": [
    "svg_raw"
  ],
  "sec-tgi-router-args-lint": [
    "max_in",
    "max_tot",
    "batch_tok"
  ],
  "sec-thinking-tag-strip-audit": [
    "total_tok",
    "think_tok",
    "traces_n"
  ],
  "srt-subtitle-clean": [
    "srt_raw"
  ],
  "subtitle-cps-vtt-convert": [
    "cap_raw",
    "max_cps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-rss-atom-feed-schema-lint": [
    "feed_raw"
  ],
  "cx-sitemap-xml-50k-lint": [
    "declared_total",
    "sitemap_raw"
  ],
  "font-license-audit": [
    "fonts_raw"
  ],
  "gcode-header-audit": [
    "gcode_raw",
    "material"
  ],
  "onet-8513-record-operating-data-results-surveillance": [
    "alerts_n",
    "pass_cnt",
    "tests_n"
  ],
  "onet-929-record-operational-data-personnel-attendance": [
    "meters_ok",
    "present_n",
    "staff_n"
  ],
  "ops-maker-color-ramp-oklch-steps": [
    "clipped_n",
    "min_l_bps",
    "steps_n"
  ],
  "ops-maker-dmx-universe-channel": [
    "patch_raw"
  ],
  "ops-maker-dolly-focal-hyperfocal": [
    "coc_um",
    "focal_mm",
    "fstop_x10"
  ],
  "ops-maker-enclosure-standoff-xy": [
    "holes_n",
    "min_clr_um",
    "screw_um"
  ],
  "ops-maker-epoxy-resin-pour-vol": [
    "ratio_a",
    "ratio_b",
    "vol_ml"
  ],
  "ops-maker-stained-glass-foil-len": [
    "perim_mm",
    "pieces_n",
    "waste_bps"
  ],
  "ops-maker-stepper-vref-tmc-calc": [
    "irms_ma",
    "rsense_mo",
    "scale_bps"
  ],
  "ops-maker-stl-manifold-bounds": [
    "nonman_e",
    "open_edges",
    "tris_n"
  ],
  "ops-maker-stl-unit-scale-check": [
    "dim_x_mm",
    "dim_y_mm",
    "plate_mm"
  ],
  "ops-maker-svg-laser-color-layers": [
    "svg_raw"
  ],
  "sec-tgi-router-args-lint": [
    "batch_tok",
    "max_in",
    "max_tot"
  ],
  "sec-thinking-tag-strip-audit": [
    "think_tok",
    "total_tok",
    "traces_n"
  ],
  "srt-subtitle-clean": [
    "srt_raw"
  ],
  "subtitle-cps-vtt-convert": [
    "cap_raw",
    "max_cps"
  ]
}.items()}
CSV_MODES = {}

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
        return _check_envelope(tid, {})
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
    ROUTES = {
        "fnt_lc": "font-license-audit",
        "gcd_hd": "gcode-header-audit",
        "okl_rm": "ops-maker-color-ramp-oklch-steps",
        "dmx_ch": "ops-maker-dmx-universe-channel",
        "hyp_fl": "ops-maker-dolly-focal-hyperfocal",
    }

    def fn_render_fl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["fonts_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        open_lic = {"OFL-1.1", "APACHE-2.0", "MIT", "UFL"}
        fcnt = 0
        ocnt = 0
        tot_kb = 0
        finds = set()
        for rec in raw.split("|"):
            s = rec.strip()
            if not s:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in s.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"fam", "file", "lic", "kb", "subset"} or not u.digits(kv["kb"]):
                return u.inv(tid, "bad_input")
            kb = int(kv["kb"])
            if kb < 1 or kb > 50000:
                return u.inv(tid, "bad_input")
            fcnt += 1
            tot_kb += kb
            if kv["lic"].upper() in open_lic:
                ocnt += 1
            else:
                finds.add("non_open_license")
            if not kv["file"].lower().endswith(".woff2"):
                finds.add("non_woff2_font")
            if kv["subset"].lower() == "full":
                finds.add("unsubset_font")
        if fcnt == 0:
            return u.inv(tid, "bad_input")
        if tot_kb > 300:
            finds.add("over_kb_budget")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "font_count": fcnt,
            "open_count": ocnt,
            "total_kb": tot_kb,
            "findings": flist,
            "audit_pass": len(flist) == 0,
        }

    def fn_render_gc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["gcode_raw"], 220)
        mat = u.str_id(d["material"], 16)
        bounds = {
            "PLA": (180, 230, 0, 70),
            "PETG": (220, 260, 60, 90),
            "ABS": (230, 270, 85, 115),
            "TPU": (200, 240, 0, 65),
        }
        if raw is None or mat not in bounds:
            return u.inv(tid, "bad_input")
        max_nz = 0
        max_bd = 0
        last_nz = -1
        last_bd = -1
        has_g28 = False
        layer_um = 200
        cmd_n = 0
        for seg in raw.split("|"):
            ln = seg.strip()
            if not ln:
                continue
            if ln.startswith(";"):
                if ln.upper().startswith(";LAYER_HEIGHT="):
                    lv = ln.split("=", 1)[1].strip()
                    if not u.digits(lv):
                        return u.inv(tid, "bad_input")
                    layer_um = int(lv)
                continue
            toks = ln.split()
            cmd = toks[0].upper()
            cmd_n += 1
            if cmd == "G28":
                has_g28 = True
            elif cmd in ("M104", "M109"):
                sv = None
                for t in toks[1:]:
                    if t.upper().startswith("S") and u.digits(t[1:]):
                        sv = int(t[1:])
                if sv is None:
                    return u.inv(tid, "bad_input")
                last_nz = sv
                if sv > max_nz:
                    max_nz = sv
            elif cmd in ("M140", "M190"):
                sv = None
                for t in toks[1:]:
                    if t.upper().startswith("S") and u.digits(t[1:]):
                        sv = int(t[1:])
                if sv is None:
                    return u.inv(tid, "bad_input")
                last_bd = sv
                if sv > max_bd:
                    max_bd = sv
        if cmd_n == 0 or max_nz == 0:
            return u.inv(tid, "bad_input")
        nlo, nhi, blo, bhi = bounds[mat]
        finds = []
        if not (nlo <= max_nz <= nhi):
            finds.append("nozzle_out_of_range")
        if not (blo <= max_bd <= bhi):
            finds.append("bed_out_of_range")
        if not has_g28:
            finds.append("missing_home_g28")
        if last_nz != 0 or (max_bd > 0 and last_bd != 0):
            finds.append("missing_cooldown")
        if layer_um > 320:
            finds.append("coarse_layer")
        finds.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "max_nozzle_c": max_nz,
            "max_bed_c": max_bd,
            "layer_um": layer_um,
            "findings": finds,
            "gcode_safe": len(finds) == 0,
        }

    def fn_render_ok(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps_n"], 2, 100)
        cl = u.int_in(d["clipped_n"], 0, 100)
        ml = u.int_in(d["min_l_bps"], 0, 10000)
        if None in (st, cl, ml) or cl > st:
            return u.inv(tid, "bad_input")
        ig = st - cl
        return {
            "task_id": tid,
            "status": "valid",
            "in_gamut": ig,
            "gamut_bps": u.div_he(ig * 10000, st),
            "ramp_clean": cl == 0,
        }

    def fn_render_dx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["patch_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        used = set()
        fcnt = 0
        tot_ch = 0
        max_end = 0
        overlaps = 0
        cursor = 1
        finds = set()
        for rec in raw.split("|"):
            s = rec.strip()
            if not s:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in s.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"id", "ch", "addr"} or not u.digits(kv["ch"]):
                return u.inv(tid, "bad_input")
            ch = int(kv["ch"])
            if ch < 1 or ch > 64:
                return u.inv(tid, "bad_input")
            if kv["addr"] == "auto":
                start = cursor
            elif u.digits(kv["addr"]) and 1 <= int(kv["addr"]) <= 512:
                start = int(kv["addr"])
            else:
                return u.inv(tid, "bad_input")
            end = start + ch - 1
            cursor = end + 1
            fcnt += 1
            tot_ch += ch
            if end > max_end:
                max_end = end
            if end > 512:
                finds.add("universe_overflow")
            hit = False
            for c in range(start, end + 1):
                if c in used:
                    hit = True
                used.add(c)
            if hit:
                overlaps += 1
                finds.add("channel_overlap")
        if fcnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "fixture_count": fcnt,
            "used_channels": tot_ch,
            "end_channel": max_end,
            "overlap_count": overlaps,
            "findings": flist,
            "patch_ok": len(flist) == 0,
        }

    def fn_render_hf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fm = u.int_in(d["focal_mm"], 8, 600)
        fs = u.int_in(d["fstop_x10"], 10, 320)
        co = u.int_in(d["coc_um"], 5, 100)
        if None in (fm, fs, co):
            return u.inv(tid, "bad_input")
        hm = u.div_he(fm * fm * 10000, fs * co) + fm
        return {
            "task_id": tid,
            "status": "valid",
            "hyper_mm": hm,
            "near_mm": u.div_he(hm, 2),
            "wide_lens": fm <= 35,
        }

    RENDER_FNS = {
        "font-license-audit": fn_render_fl,
        "gcode-header-audit": fn_render_gc,
        "ops-maker-color-ramp-oklch-steps": fn_render_ok,
        "ops-maker-dmx-universe-channel": fn_render_dx,
        "ops-maker-dolly-focal-hyperfocal": fn_render_hf,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "enc_st": "ops-maker-enclosure-standoff-xy",
        "epx_vl": "ops-maker-epoxy-resin-pour-vol",
        "gls_fl": "ops-maker-stained-glass-foil-len",
        "tmc_vr": "ops-maker-stepper-vref-tmc-calc",
        "stl_mf": "ops-maker-stl-manifold-bounds",
    }

    def fn_render_es(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hn = u.int_in(d["holes_n"], 2, 100)
        mc = u.int_in(d["min_clr_um"], 500, 50000)
        sc = u.int_in(d["screw_um"], 1000, 12000)
        if None in (hn, mc, sc) or mc < sc:
            return u.inv(tid, "bad_input")
        mg = mc - sc
        return {
            "task_id": tid,
            "status": "valid",
            "margin_um": mg,
            "clr_ok": mg >= 500,
        }

    def fn_render_ep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vl = u.int_in(d["vol_ml"], 10, 50000)
        ra = u.int_in(d["ratio_a"], 1, 20)
        rb = u.int_in(d["ratio_b"], 1, 20)
        if None in (vl, ra, rb):
            return u.inv(tid, "bad_input")
        pa = u.div_he(vl * ra, ra + rb)
        return {
            "task_id": tid,
            "status": "valid",
            "part_a_ml": pa,
            "part_b_ml": vl - pa,
            "large_pour": vl >= 500,
        }

    def fn_render_gf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["pieces_n"], 1, 5000)
        pm = u.int_in(d["perim_mm"], 50, 5000000)
        wb = u.int_in(d["waste_bps"], 0, 5000)
        if None in (pn, pm, wb):
            return u.inv(tid, "bad_input")
        gm = pm + u.div_he(pm * wb, 10000)
        rl = (gm + 32999) // 33000
        return {
            "task_id": tid,
            "status": "valid",
            "gross_mm": gm,
            "rolls_need": rl,
            "multi_roll": rl > 1,
        }

    def fn_render_tv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ir = u.int_in(d["irms_ma"], 100, 4000)
        rs = u.int_in(d["rsense_mo"], 50, 500)
        sb = u.int_in(d["scale_bps"], 5000, 20000)
        if None in (ir, rs, sb):
            return u.inv(tid, "bad_input")
        vr = u.div_he(ir * (rs + 20) * sb, 1000000)
        return {
            "task_id": tid,
            "status": "valid",
            "vref_mv": vr,
            "vref_safe": vr <= 2500,
        }

    def fn_render_sm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["tris_n"], 4, 10000000)
        oe = u.int_in(d["open_edges"], 0, 1000000)
        nm = u.int_in(d["nonman_e"], 0, 1000000)
        if None in (tr, oe, nm):
            return u.inv(tid, "bad_input")
        df = oe + nm
        return {
            "task_id": tid,
            "status": "valid",
            "defect_e": df,
            "closed_mesh": df == 0,
            "high_poly": tr >= 100000,
        }

    RENDER_FNS = {
        "ops-maker-enclosure-standoff-xy": fn_render_es,
        "ops-maker-epoxy-resin-pour-vol": fn_render_ep,
        "ops-maker-stained-glass-foil-len": fn_render_gf,
        "ops-maker-stepper-vref-tmc-calc": fn_render_tv,
        "ops-maker-stl-manifold-bounds": fn_render_sm,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "stl_sc": "ops-maker-stl-unit-scale-check",
        "svg_ls": "ops-maker-svg-laser-color-layers",
        "srt_cl": "srt-subtitle-clean",
        "srv_op": "onet-8513-record-operating-data-results-surveillance",
        "att_mt": "onet-929-record-operational-data-personnel-attendance",
    }

    def fn_render_sc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dx = u.int_in(d["dim_x_mm"], 1, 5000)
        dy = u.int_in(d["dim_y_mm"], 1, 5000)
        pl = u.int_in(d["plate_mm"], 50, 1000)
        if None in (dx, dy, pl):
            return u.inv(tid, "bad_input")
        mx = dx if dx >= dy else dy
        return {
            "task_id": tid,
            "status": "valid",
            "max_xy_mm": mx,
            "fits_plate": mx <= pl,
            "tiny_inch": mx <= 15,
        }

    def fn_render_sv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["svg_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _dec100(s):
            if "." in s:
                a, b = s.split(".", 1)
                if (a and not u.digits(a)) or not u.digits(b):
                    return None
                b2 = (b + "00")[:2]
                return (int(a) if a else 0) * 100 + int(b2)
            return int(s) * 100 if u.digits(s) else None

        ecnt = 0
        cut_n = 0
        scr_n = 0
        eng_n = 0
        finds = set()
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or not s.startswith("<") or ">" not in s:
                return u.inv(tid, "bad_input")
            head = s[1:s.find(">")].strip()
            if head.endswith("/"):
                head = head[:-1].strip()
            toks = head.split()
            if not toks or toks[0].lower() not in ("path", "rect", "circle", "line", "polygon", "text"):
                return u.inv(tid, "bad_input")
            attrs = {}
            for t in toks[1:]:
                if "=" in t:
                    ak, av = t.split("=", 1)
                    attrs[ak.lower()] = av.strip("'").lower()
            ecnt += 1
            st = attrs.get("stroke", "none")
            fl = attrs.get("fill", "none")
            sw_s = attrs.get("stroke-width", "0")
            sw_x100 = _dec100(sw_s)
            if sw_x100 is None:
                return u.inv(tid, "bad_input")
            if st == "#ff0000":
                cut_n += 1
                if sw_x100 == 0 or sw_x100 > 10:
                    finds.add("thick_cut_stroke")
                if fl != "none":
                    finds.add("filled_cut_path")
            elif st == "#0000ff":
                scr_n += 1
                if sw_x100 == 0 or sw_x100 > 10:
                    finds.add("thick_cut_stroke")
            elif st == "#000000" or fl == "#000000":
                eng_n += 1
            else:
                finds.add("nonstandard_laser_rgb")
        if ecnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "elem_count": ecnt,
            "cut_count": cut_n,
            "score_count": scr_n,
            "engrave_count": eng_n,
            "findings": flist,
            "laser_ok": len(flist) == 0,
        }

    def fn_render_sr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["srt_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _ts_ms(ts):
            if len(ts) != 12 or ts[2] != ":" or ts[5] != ":" or ts[8] != ",":
                return None
            hh, mm, ss, ms = ts[0:2], ts[3:5], ts[6:8], ts[9:12]
            if not (u.digits(hh) and u.digits(mm) and u.digits(ss) and u.digits(ms)):
                return None
            h, m, s, ml = int(hh), int(mm), int(ss), int(ms)
            if m >= 60 or s >= 60:
                return None
            return ((h * 3600) + (m * 60) + s) * 1000 + ml

        cues = 0
        overlaps = 0
        empties = 0
        tot_dur = 0
        prev_end = -1
        finds = set()
        for idx, rec in enumerate(raw.split("|"), 1):
            parts = rec.strip().split(";")
            if len(parts) != 3 or not u.digits(parts[0]) or "-->" not in parts[1]:
                return u.inv(tid, "bad_input")
            if int(parts[0]) != idx:
                finds.add("renumbered_seq")
            t1_s, t2_s = parts[1].split("-->", 1)
            t1 = _ts_ms(t1_s.strip())
            t2 = _ts_ms(t2_s.strip())
            if t1 is None or t2 is None:
                return u.inv(tid, "bad_input")
            cues += 1
            if t2 <= t1:
                finds.add("reversed_cue")
            else:
                tot_dur += t2 - t1
            if prev_end > t1:
                overlaps += 1
                finds.add("overlap_cue")
            prev_end = t2
            if not parts[2].strip() or parts[2].strip() == "-":
                empties += 1
                finds.add("empty_cue")
        if cues == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "cue_count": cues,
            "overlap_count": overlaps,
            "empty_count": empties,
            "total_dur_ms": tot_dur,
            "findings": flist,
            "srt_valid": len(flist) == 0,
        }

    def fn_render_so(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tests_n"], 1, 50000)
        pc = u.int_in(d["pass_cnt"], 0, 50000)
        al = u.int_in(d["alerts_n"], 0, 5000)
        if None in (tn, pc, al) or pc > tn:
            return u.inv(tid, "bad_input")
        fc = tn - pc
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": fc,
            "pass_bps": u.div_he(pc * 10000, tn),
            "nominal": fc == 0 and al == 0,
        }

    def fn_render_am(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["staff_n"], 1, 10000)
        pr = u.int_in(d["present_n"], 0, 10000)
        mt = u.int_in(d["meters_ok"], 0, 5000)
        if None in (st, pr, mt) or pr > st:
            return u.inv(tid, "bad_input")
        ab = st - pr
        return {
            "task_id": tid,
            "status": "valid",
            "absent_n": ab,
            "att_bps": u.div_he(pr * 10000, st),
            "full_shift": ab == 0 and mt >= 1,
        }

    RENDER_FNS = {
        "ops-maker-stl-unit-scale-check": fn_render_sc,
        "ops-maker-svg-laser-color-layers": fn_render_sv,
        "srt-subtitle-clean": fn_render_sr,
        "onet-8513-record-operating-data-results-surveillance": fn_render_so,
        "onet-929-record-operational-data-personnel-attendance": fn_render_am,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "rss_ln": "cx-rss-atom-feed-schema-lint",
        "smp_ln": "cx-sitemap-xml-50k-lint",
        "vtt_cp": "subtitle-cps-vtt-convert",
        "tgi_ar": "sec-tgi-router-args-lint",
        "thk_st": "sec-thinking-tag-strip-audit",
    }

    def fn_render_rs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["feed_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _tag_val(s, name):
            o = f"<{name}>"
            c = f"</{name}>"
            i = s.find(o)
            if i < 0:
                return None
            j = s.find(c, i + len(o))
            return s[i + len(o):j].strip() if j >= 0 else None

        ecnt = 0
        enc_bytes = 0
        finds = set()
        for blk in raw.split("|"):
            s = blk.strip()
            if not s or not (s.startswith("<entry>") or s.startswith("<item>")):
                return u.inv(tid, "bad_input")
            ecnt += 1
            title = _tag_val(s, "title")
            eid = _tag_val(s, "id") or _tag_val(s, "guid")
            dt = _tag_val(s, "updated") or _tag_val(s, "pubDate")
            if not title:
                finds.add("missing_title")
            if not eid:
                finds.add("missing_id")
            if not dt or u.parse_date(dt[:10]) is None:
                finds.add("bad_date")
            ep = s.find("<enclosure ")
            if ep >= 0:
                eg = s.find(">", ep)
                if eg < 0:
                    return u.inv(tid, "bad_input")
                attrs = {}
                for t in s[ep + 11:eg].strip().rstrip("/").split():
                    if "=" in t:
                        ak, av = t.split("=", 1)
                        attrs[ak.lower()] = av.strip("'")
                lv = attrs.get("length", "")
                mt = attrs.get("type", "")
                if not u.digits(lv) or int(lv) <= 0:
                    finds.add("bad_enclosure_len")
                else:
                    enc_bytes += int(lv)
                if not mt.startswith(("audio/", "video/", "image/")):
                    finds.add("bad_enclosure_mime")
        if ecnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": ecnt,
            "total_enclosure_bytes": enc_bytes,
            "findings": flist,
            "feed_valid": len(flist) == 0,
        }

    def fn_render_sp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["sitemap_raw"], 220)
        dtot = u.int_in(d["declared_total"], 1, 200000)
        if raw is None or dtot is None:
            return u.inv(tid, "bad_input")

        def _tv(s, nm):
            o, c = f"<{nm}>", f"</{nm}>"
            i = s.find(o)
            if i < 0:
                return ""
            j = s.find(c, i + len(o))
            return s[i + len(o):j].strip() if j >= 0 else ""

        seen = set()
        pcnt = 0
        ok200 = 0
        finds = set()
        if dtot > 50000:
            finds.add("over_50k_limit")
        for blk in raw.split("|"):
            s = blk.strip()
            if not s.startswith("<url>") or not s.endswith("</url>"):
                return u.inv(tid, "bad_input")
            pcnt += 1
            loc = _tv(s, "loc")
            lm = _tv(s, "lastmod")
            st = _tv(s, "status")
            if not loc.startswith("https://"):
                finds.add("non_https_loc")
            if loc in seen:
                finds.add("duplicate_loc")
            seen.add(loc)
            if len(lm) < 10 or u.parse_date(lm[:10]) is None:
                finds.add("bad_lastmod")
            if st == "200":
                ok200 += 1
            else:
                finds.add("non_200_url")
        if pcnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "parsed_urls": pcnt,
            "ok200_count": ok200,
            "over_50k": dtot > 50000,
            "findings": flist,
            "sitemap_ok": len(flist) == 0,
        }

    def fn_render_vt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cap_raw"], 220)
        mc = u.int_in(d["max_cps"], 5, 50)
        if raw is None or mc is None:
            return u.inv(tid, "bad_input")

        def _pms(ts):
            norm = ts.replace(",", ".")
            if len(norm) != 12 or norm[2] != ":" or norm[5] != ":" or norm[8] != ".":
                return None, ""
            a, b, c, m = norm[:2], norm[3:5], norm[6:8], norm[9:]
            if not (u.digits(a) and u.digits(b) and u.digits(c) and u.digits(m)):
                return None, ""
            hh, mm, ss, ms = int(a), int(b), int(c), int(m)
            if mm >= 60 or ss >= 60:
                return None, ""
            return ((hh * 3600) + (mm * 60) + ss) * 1000 + ms, norm

        cues = 0
        max_cx10 = 0
        over = 0
        first_vtt = ""
        for rec in raw.split("|"):
            parts = rec.strip().split(";", 1)
            if len(parts) != 2 or "-->" not in parts[0] or not parts[1].strip():
                return u.inv(tid, "bad_input")
            s1, s2 = parts[0].split("-->", 1)
            t1, n1 = _pms(s1.strip())
            t2, n2 = _pms(s2.strip())
            if t1 is None or t2 is None or t2 <= t1:
                return u.inv(tid, "bad_input")
            cues += 1
            if not first_vtt:
                first_vtt = f"{n1} --> {n2}"
            dur = t2 - t1
            cx = u.div_he(len(parts[1].strip()) * 10000, dur)
            if cx > max_cx10:
                max_cx10 = cx
            if cx > mc * 10:
                over += 1
        if cues == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "cue_count": cues,
            "max_cps_x10": max_cx10,
            "over_cps_count": over,
            "vtt_header": "WEBVTT",
            "vtt_preview": first_vtt,
            "cps_ok": over == 0,
        }

    def fn_render_tg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mi = u.int_in(d["max_in"], 64, 262144)
        mt = u.int_in(d["max_tot"], 128, 524288)
        bt = u.int_in(d["batch_tok"], 128, 2097152)
        if None in (mi, mt, bt) or mt < mi:
            return u.inv(tid, "bad_input")
        hd = mt - mi
        return {
            "task_id": tid,
            "status": "valid",
            "gen_headroom": hd,
            "args_valid": hd >= 256 and bt >= mt,
        }

    def fn_render_tk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["total_tok"], 1, 10000000)
        th = u.int_in(d["think_tok"], 0, 10000000)
        tn = u.int_in(d["traces_n"], 1, 50000)
        if None in (tt, th, tn) or th > tt:
            return u.inv(tid, "bad_input")
        tb = u.div_he(th * 10000, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "ans_tok": tt - th,
            "think_bps": tb,
            "heavy_think": tb >= 5000,
        }

    RENDER_FNS = {
        "cx-rss-atom-feed-schema-lint": fn_render_rs,
        "cx-sitemap-xml-50k-lint": fn_render_sp,
        "subtitle-cps-vtt-convert": fn_render_vt,
        "sec-tgi-router-args-lint": fn_render_tg,
        "sec-thinking-tag-strip-audit": fn_render_tk,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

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
