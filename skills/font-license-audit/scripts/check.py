#!/usr/bin/env python3
"""Clean-room independent verifier for font-license-audit."""
from __future__ import annotations
import re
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

    def fn_check_fl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["fonts_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        ok_l = ("OFL-1.1", "APACHE-2.0", "MIT", "UFL")
        nf = 0
        no = 0
        sk = 0
        issues = set()
        for blk in txt.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in s.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if set(mp) != {"fam", "file", "lic", "kb", "subset"} or not u.digits(mp["kb"]):
                return u.inv(tid, "bad_input")
            kval = int(mp["kb"])
            if kval == 0 or kval > 50000:
                return u.inv(tid, "bad_input")
            nf += 1
            sk += kval
            if mp["lic"].upper() in ok_l:
                no += 1
            else:
                issues.add("non_open_license")
            if not mp["file"].lower().endswith(".woff2"):
                issues.add("non_woff2_font")
            if mp["subset"].lower() == "full":
                issues.add("unsubset_font")
        if nf == 0:
            return u.inv(tid, "bad_input")
        if sk > 300:
            issues.add("over_kb_budget")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "font_count": nf,
            "open_count": no,
            "total_kb": sk,
            "findings": out_f,
            "audit_pass": not out_f,
        }

    def fn_check_gc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["gcode_raw"], 220)
        mt = u.str_id(d["material"], 16)
        spec = {
            "PLA": (180, 230, 0, 70),
            "PETG": (220, 260, 60, 90),
            "ABS": (230, 270, 85, 115),
            "TPU": (200, 240, 0, 65),
        }
        if txt is None or mt not in spec:
            return u.inv(tid, "bad_input")
        hi_n = 0
        hi_b = 0
        end_n = -1
        end_b = -1
        homed = False
        lh = 200
        ncmd = 0
        for chunk in txt.split("|"):
            s = chunk.strip()
            if not s:
                continue
            if s[0] == ";":
                if s.upper().startswith(";LAYER_HEIGHT="):
                    val = s[14:].strip()
                    if not u.digits(val):
                        return u.inv(tid, "bad_input")
                    lh = int(val)
                continue
            parts = s.split()
            op = parts[0].upper()
            ncmd += 1
            if op == "G28":
                homed = True
            elif op in ("M104", "M109", "M140", "M190"):
                stemp = -1
                for p in parts[1:]:
                    if p[:1].upper() == "S" and u.digits(p[1:]):
                        stemp = int(p[1:])
                if stemp < 0:
                    return u.inv(tid, "bad_input")
                if op in ("M104", "M109"):
                    end_n = stemp
                    hi_n = max(hi_n, stemp)
                else:
                    end_b = stemp
                    hi_b = max(hi_b, stemp)
        if ncmd == 0 or hi_n == 0:
            return u.inv(tid, "bad_input")
        a, b, c, e = spec[mt]
        issues = []
        if hi_n < a or hi_n > b:
            issues.append("nozzle_out_of_range")
        if hi_b < c or hi_b > e:
            issues.append("bed_out_of_range")
        if not homed:
            issues.append("missing_home_g28")
        if end_n != 0 or (hi_b > 0 and end_b != 0):
            issues.append("missing_cooldown")
        if lh > 320:
            issues.append("coarse_layer")
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "max_nozzle_c": hi_n,
            "max_bed_c": hi_b,
            "layer_um": lh,
            "findings": issues,
            "gcode_safe": not issues,
        }

    def fn_check_ok(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["steps_n"], 2, 100)
        c = u.int_in(d["clipped_n"], 0, 100)
        l = u.int_in(d["min_l_bps"], 0, 10000)
        if any(v is None for v in (s, c, l)) or c > s:
            return u.inv(tid, "bad_input")
        good = s - c
        bps = rhe(good * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "in_gamut": good,
            "gamut_bps": bps,
            "ramp_clean": not (c > 0),
        }

    def fn_check_dx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["patch_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        occ = set()
        nf = 0
        sum_c = 0
        hi_c = 0
        ov = 0
        nxt = 1
        issues = set()
        for blk in txt.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in s.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if set(mp) != {"id", "ch", "addr"} or not u.digits(mp["ch"]):
                return u.inv(tid, "bad_input")
            fp = int(mp["ch"])
            if fp < 1 or fp > 64:
                return u.inv(tid, "bad_input")
            if mp["addr"] == "auto":
                st = nxt
            elif u.digits(mp["addr"]) and 1 <= int(mp["addr"]) <= 512:
                st = int(mp["addr"])
            else:
                return u.inv(tid, "bad_input")
            en = st + fp - 1
            nxt = en + 1
            nf += 1
            sum_c += fp
            hi_c = max(hi_c, en)
            if en > 512:
                issues.add("universe_overflow")
            rng = set(range(st, en + 1))
            if occ & rng:
                ov += 1
                issues.add("channel_overlap")
            occ |= rng
        if nf == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "fixture_count": nf,
            "used_channels": sum_c,
            "end_channel": hi_c,
            "overlap_count": ov,
            "findings": out_f,
            "patch_ok": not out_f,
        }

    def fn_check_hf(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["focal_mm"], 8, 600)
        n = u.int_in(d["fstop_x10"], 10, 320)
        c = u.int_in(d["coc_um"], 5, 100)
        if any(v is None for v in (f, n, c)):
            return u.inv(tid, "bad_input")
        hyp = f + rhe(f * f * 10000, n * c)
        half = rhe(hyp, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "hyper_mm": hyp,
            "near_mm": half,
            "wide_lens": not (f > 35),
        }

    CHECK_FNS = {
        "font-license-audit": fn_check_fl,
        "gcode-header-audit": fn_check_gc,
        "ops-maker-color-ramp-oklch-steps": fn_check_ok,
        "ops-maker-dmx-universe-channel": fn_check_dx,
        "ops-maker-dolly-focal-hyperfocal": fn_check_hf,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "enc_st": "ops-maker-enclosure-standoff-xy",
        "epx_vl": "ops-maker-epoxy-resin-pour-vol",
        "gls_fl": "ops-maker-stained-glass-foil-len",
        "tmc_vr": "ops-maker-stepper-vref-tmc-calc",
        "stl_mf": "ops-maker-stl-manifold-bounds",
    }

    def fn_check_es(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["holes_n"], 2, 100)
        c = u.int_in(d["min_clr_um"], 500, 50000)
        s = u.int_in(d["screw_um"], 1000, 12000)
        if any(v is None for v in (h, c, s)) or s > c:
            return u.inv(tid, "bad_input")
        gap = c - s
        return {
            "task_id": tid,
            "status": "valid",
            "margin_um": gap,
            "clr_ok": not (gap < 500),
        }

    def fn_check_ep(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vol_ml"], 10, 50000)
        a = u.int_in(d["ratio_a"], 1, 20)
        b = u.int_in(d["ratio_b"], 1, 20)
        if any(x is None for x in (v, a, b)):
            return u.inv(tid, "bad_input")
        den = a + b
        ma = rhe(v * a, den)
        mb = v - ma
        return {
            "task_id": tid,
            "status": "valid",
            "part_a_ml": ma,
            "part_b_ml": mb,
            "large_pour": not (v < 500),
        }

    def fn_check_gf(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["pieces_n"], 1, 5000)
        p = u.int_in(d["perim_mm"], 50, 5000000)
        w = u.int_in(d["waste_bps"], 0, 5000)
        if any(v is None for v in (n, p, w)):
            return u.inv(tid, "bad_input")
        tot = p + rhe(p * w, 10000)
        q, r = divmod(tot, 33000)
        rolls = q + (1 if r else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_mm": tot,
            "rolls_need": rolls,
            "multi_roll": rolls >= 2,
        }

    def fn_check_tv(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["irms_ma"], 100, 4000)
        r = u.int_in(d["rsense_mo"], 50, 500)
        s = u.int_in(d["scale_bps"], 5000, 20000)
        if any(v is None for v in (i, r, s)):
            return u.inv(tid, "bad_input")
        num = i * (r + 20) * s
        mv = rhe(num, 1000000)
        return {
            "task_id": tid,
            "status": "valid",
            "vref_mv": mv,
            "vref_safe": not (mv > 2500),
        }

    def fn_check_sm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tris_n"], 4, 10000000)
        o = u.int_in(d["open_edges"], 0, 1000000)
        m = u.int_in(d["nonman_e"], 0, 1000000)
        if any(v is None for v in (t, o, m)):
            return u.inv(tid, "bad_input")
        bad = o + m
        return {
            "task_id": tid,
            "status": "valid",
            "defect_e": bad,
            "closed_mesh": not (bad > 0),
            "high_poly": not (t < 100000),
        }

    CHECK_FNS = {
        "ops-maker-enclosure-standoff-xy": fn_check_es,
        "ops-maker-epoxy-resin-pour-vol": fn_check_ep,
        "ops-maker-stained-glass-foil-len": fn_check_gf,
        "ops-maker-stepper-vref-tmc-calc": fn_check_tv,
        "ops-maker-stl-manifold-bounds": fn_check_sm,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "stl_sc": "ops-maker-stl-unit-scale-check",
        "svg_ls": "ops-maker-svg-laser-color-layers",
        "srt_cl": "srt-subtitle-clean",
        "srv_op": "onet-8513-record-operating-data-results-surveillance",
        "att_mt": "onet-929-record-operational-data-personnel-attendance",
    }

    def fn_check_sc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["dim_x_mm"], 1, 5000)
        y = u.int_in(d["dim_y_mm"], 1, 5000)
        p = u.int_in(d["plate_mm"], 50, 1000)
        if any(v is None for v in (x, y, p)):
            return u.inv(tid, "bad_input")
        span = max(x, y)
        return {
            "task_id": tid,
            "status": "valid",
            "max_xy_mm": span,
            "fits_plate": not (span > p),
            "tiny_inch": not (span > 15),
        }

    def fn_check_sv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["svg_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")

        def _hund(v):
            dot = v.find(".")
            if dot >= 0:
                p1, p2 = v[:dot], v[dot + 1:]
                if (p1 and not u.digits(p1)) or not u.digits(p2):
                    return None
                return (int(p1) if p1 else 0) * 100 + int((p2 + "00")[:2])
            return int(v) * 100 if u.digits(v) else None

        ne = 0
        nc = 0
        ns = 0
        ng = 0
        issues = set()
        for blk in txt.split("|"):
            s = blk.strip()
            gt = s.find(">")
            if not s.startswith("<") or gt <= 1:
                return u.inv(tid, "bad_input")
            inner = s[1:gt].strip()
            if inner.endswith("/"):
                inner = inner[:-1].strip()
            parts = inner.split()
            if not parts or parts[0].lower() not in ("path", "rect", "circle", "line", "polygon", "text"):
                return u.inv(tid, "bad_input")
            am = {}
            for p in parts[1:]:
                eq = p.find("=")
                if eq > 0:
                    am[p[:eq].lower()] = p[eq + 1:].strip("'").lower()
            ne += 1
            sc = am.get("stroke", "none")
            fc = am.get("fill", "none")
            sw = _hund(am.get("stroke-width", "0"))
            if sw is None:
                return u.inv(tid, "bad_input")
            if sc == "#ff0000":
                nc += 1
                if sw == 0 or sw > 10:
                    issues.add("thick_cut_stroke")
                if fc != "none":
                    issues.add("filled_cut_path")
            elif sc == "#0000ff":
                ns += 1
                if sw == 0 or sw > 10:
                    issues.add("thick_cut_stroke")
            elif sc == "#000000" or fc == "#000000":
                ng += 1
            else:
                issues.add("nonstandard_laser_rgb")
        if ne == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "elem_count": ne,
            "cut_count": nc,
            "score_count": ns,
            "engrave_count": ng,
            "findings": out_f,
            "laser_ok": not out_f,
        }

    def fn_check_sr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["srt_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")

        def _ms(s):
            if len(s) != 12 or s[2] != ":" or s[5] != ":" or s[8] != ",":
                return None
            a, b, c, m = s[:2], s[3:5], s[6:8], s[9:]
            if not (u.digits(a) and u.digits(b) and u.digits(c) and u.digits(m)):
                return None
            hi, mi, si, mli = int(a), int(b), int(c), int(m)
            if mi > 59 or si > 59:
                return None
            return mli + 1000 * (si + 60 * (mi + 60 * hi))

        nc = 0
        nov = 0
        nem = 0
        dur = 0
        last_e = -1
        issues = set()
        rows = txt.split("|")
        for pos in range(len(rows)):
            seg = rows[pos].strip().split(";")
            if len(seg) != 3 or not u.digits(seg[0]):
                return u.inv(tid, "bad_input")
            if int(seg[0]) != pos + 1:
                issues.add("renumbered_seq")
            ar = seg[1].find("-->")
            if ar < 0:
                return u.inv(tid, "bad_input")
            st = _ms(seg[1][:ar].strip())
            en = _ms(seg[1][ar + 3:].strip())
            if st is None or en is None:
                return u.inv(tid, "bad_input")
            nc += 1
            if en <= st:
                issues.add("reversed_cue")
            else:
                dur += en - st
            if last_e > st:
                nov += 1
                issues.add("overlap_cue")
            last_e = en
            body = seg[2].strip()
            if not body or body == "-":
                nem += 1
                issues.add("empty_cue")
        if nc == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "cue_count": nc,
            "overlap_count": nov,
            "empty_count": nem,
            "total_dur_ms": dur,
            "findings": out_f,
            "srt_valid": not out_f,
        }

    def fn_check_so(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tests_n"], 1, 50000)
        p = u.int_in(d["pass_cnt"], 0, 50000)
        a = u.int_in(d["alerts_n"], 0, 5000)
        if any(v is None for v in (t, p, a)) or p > t:
            return u.inv(tid, "bad_input")
        bad = t - p
        bps = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": bad,
            "pass_bps": bps,
            "nominal": not (bad > 0 or a > 0),
        }

    def fn_check_am(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["staff_n"], 1, 10000)
        p = u.int_in(d["present_n"], 0, 10000)
        m = u.int_in(d["meters_ok"], 0, 5000)
        if any(v is None for v in (s, p, m)) or p > s:
            return u.inv(tid, "bad_input")
        out = s - p
        bps = rhe(p * 10000, s)
        ok = False
        if out == 0 and m > 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "absent_n": out,
            "att_bps": bps,
            "full_shift": ok,
        }

    CHECK_FNS = {
        "ops-maker-stl-unit-scale-check": fn_check_sc,
        "ops-maker-svg-laser-color-layers": fn_check_sv,
        "srt-subtitle-clean": fn_check_sr,
        "onet-8513-record-operating-data-results-surveillance": fn_check_so,
        "onet-929-record-operational-data-personnel-attendance": fn_check_am,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "rss_ln": "cx-rss-atom-feed-schema-lint",
        "smp_ln": "cx-sitemap-xml-50k-lint",
        "vtt_cp": "subtitle-cps-vtt-convert",
        "tgi_ar": "sec-tgi-router-args-lint",
        "thk_st": "sec-thinking-tag-strip-audit",
    }

    def fn_check_rs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["feed_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")

        def _get(s, nm):
            a = "<" + nm + ">"
            b = "</" + nm + ">"
            p = s.find(a)
            if p == -1:
                return ""
            q = s.find(b, p + len(a))
            return s[p + len(a):q].strip() if q != -1 else ""

        ne = 0
        eb = 0
        issues = set()
        for seg in txt.split("|"):
            s = seg.strip()
            if not (s.startswith("<entry>") or s.startswith("<item>")):
                return u.inv(tid, "bad_input")
            ne += 1
            if not _get(s, "title"):
                issues.add("missing_title")
            if not (_get(s, "id") or _get(s, "guid")):
                issues.add("missing_id")
            dv = _get(s, "updated") or _get(s, "pubDate")
            if len(dv) < 10 or u.parse_date(dv[:10]) is None:
                issues.add("bad_date")
            pos = s.find("<enclosure ")
            if pos != -1:
                gt = s.find(">", pos)
                if gt == -1:
                    return u.inv(tid, "bad_input")
                am = {}
                for tok in s[pos + 11:gt].strip().rstrip("/").split():
                    eq = tok.find("=")
                    if eq > 0:
                        am[tok[:eq].lower()] = tok[eq + 1:].strip("'")
                ln = am.get("length", "")
                tp = am.get("type", "")
                if u.digits(ln) and int(ln) > 0:
                    eb += int(ln)
                else:
                    issues.add("bad_enclosure_len")
                if not (tp.startswith("audio/") or tp.startswith("video/") or tp.startswith("image/")):
                    issues.add("bad_enclosure_mime")
        if ne == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": ne,
            "total_enclosure_bytes": eb,
            "findings": out_f,
            "feed_valid": not out_f,
        }

    def fn_check_sp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["sitemap_raw"], 220)
        tot = u.int_in(d["declared_total"], 1, 200000)
        if txt is None or tot is None:
            return u.inv(tid, "bad_input")

        def _x(s, t):
            a, b = "<" + t + ">", "</" + t + ">"
            i = s.find(a)
            j = s.find(b, i + len(a)) if i != -1 else -1
            return s[i + len(a):j].strip() if j != -1 else ""

        dups = set()
        np = 0
        n200 = 0
        issues = set()
        big = tot > 50000
        if big:
            issues.add("over_50k_limit")
        for seg in txt.split("|"):
            s = seg.strip()
            if not (s.startswith("<url>") and s.endswith("</url>")):
                return u.inv(tid, "bad_input")
            np += 1
            u_v = _x(s, "loc")
            lm = _x(s, "lastmod")
            sc = _x(s, "status")
            if not u_v.startswith("https://"):
                issues.add("non_https_loc")
            if u_v in dups:
                issues.add("duplicate_loc")
            dups.add(u_v)
            if len(lm) < 10 or u.parse_date(lm[:10]) is None:
                issues.add("bad_lastmod")
            if sc == "200":
                n200 += 1
            else:
                issues.add("non_200_url")
        if np == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "parsed_urls": np,
            "ok200_count": n200,
            "over_50k": big,
            "findings": out_f,
            "sitemap_ok": not out_f,
        }

    def fn_check_vt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cap_raw"], 220)
        lim = u.int_in(d["max_cps"], 5, 50)
        if txt is None or lim is None:
            return u.inv(tid, "bad_input")

        def _to_ms(s):
            v = s.replace(",", ".")
            if len(v) != 12 or v[2] != ":" or v[5] != ":" or v[8] != ".":
                return None, ""
            p = (v[0:2], v[3:5], v[6:8], v[9:12])
            if not all(u.digits(x) for x in p):
                return None, ""
            h, m, sc, ml = int(p[0]), int(p[1]), int(p[2]), int(p[3])
            if m > 59 or sc > 59:
                return None, ""
            return ml + 1000 * (sc + 60 * (m + 60 * h)), v

        nc = 0
        hi = 0
        ov = 0
        prev = ""
        for blk in txt.split("|"):
            s = blk.strip()
            sc = s.find(";")
            if sc <= 0:
                return u.inv(tid, "bad_input")
            tm, body = s[:sc].strip(), s[sc + 1:].strip()
            ar = tm.find("-->")
            if ar < 0 or not body:
                return u.inv(tid, "bad_input")
            t1, v1 = _to_ms(tm[:ar].strip())
            t2, v2 = _to_ms(tm[ar + 3:].strip())
            if t1 is None or t2 is None or t2 <= t1:
                return u.inv(tid, "bad_input")
            nc += 1
            if not prev:
                prev = v1 + " --> " + v2
            dur = t2 - t1
            q, r = divmod(len(body) * 10000, dur)
            if 2 * r > dur or (2 * r == dur and (q & 1)):
                q += 1
            hi = max(hi, q)
            if q > lim * 10:
                ov += 1
        if nc == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "cue_count": nc,
            "max_cps_x10": hi,
            "over_cps_count": ov,
            "vtt_header": "WEBVTT",
            "vtt_preview": prev,
            "cps_ok": ov == 0,
        }

    def fn_check_tg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["max_in"], 64, 262144)
        t = u.int_in(d["max_tot"], 128, 524288)
        b = u.int_in(d["batch_tok"], 128, 2097152)
        if any(v is None for v in (i, t, b)) or i > t:
            return u.inv(tid, "bad_input")
        room = t - i
        ok = False
        if room > 255 and b >= t:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "gen_headroom": room,
            "args_valid": ok,
        }

    def fn_check_tk(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["total_tok"], 1, 10000000)
        h = u.int_in(d["think_tok"], 0, 10000000)
        n = u.int_in(d["traces_n"], 1, 50000)
        if any(v is None for v in (t, h, n)) or h > t:
            return u.inv(tid, "bad_input")
        rem = t - h
        bps = rhe(h * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "ans_tok": rem,
            "think_bps": bps,
            "heavy_think": not (bps < 5000),
        }

    CHECK_FNS = {
        "cx-rss-atom-feed-schema-lint": fn_check_rs,
        "cx-sitemap-xml-50k-lint": fn_check_sp,
        "subtitle-cps-vtt-convert": fn_check_vt,
        "sec-tgi-router-args-lint": fn_check_tg,
        "sec-thinking-tag-strip-audit": fn_check_tk,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Blog/podcast RSS 2.0 & Atom feeds to RFC 4287 XML, pubDate & enclosure byte QA": "cx-rss-atom-feed-schema-lint",
  "XML sitemap & sitemap-index dump to 50k-URL limit, ISO lastmod & 200-URL lint": "cx-sitemap-xml-50k-lint",
  "Project font files & CSS @font-face to license & subset inventory JSON": "font-license-audit",
  "3D printer G-code header/footer to temp, layer & filament safety audit": "gcode-header-audit",
  "Record operating data, such as the results of surveillance tests": "onet-8513-record-operating-data-results-surveillance",
  "Record operational data, personnel attendance, or meter and gauge readings on specified forms": "onet-929-record-operational-data-personnel-attendance",
  "Brand base hex + 10 lightness steps to OKLCH ramp & sRGB gamut-clip QA": "ops-maker-color-ramp-oklch-steps",
  "Stage lighting fixture list (DMX footprint) to collision-free patch map": "ops-maker-dmx-universe-channel",
  "Sensor CoC mm, focal length mm, f-stop & subject dist to DOF & hyperfocal": "ops-maker-dolly-focal-hyperfocal",
  "PCB hole XY coordinates + M2.5/M3 screw specs to standoff & clearance QA": "ops-maker-enclosure-standoff-xy",
  "Mold cavity dimensions + resin mix ratio (1:1/2:1) to Part-A & Part-B mL": "ops-maker-epoxy-resin-pour-vol",
  "Stained glass piece perimeters + lead/foil specs to foil ft & solder oz": "ops-maker-stained-glass-foil-len",
  "Stepper rated RMS amps, Rsense Ohm & TMC driver IC to Vref mV & IRUN": "ops-maker-stepper-vref-tmc-calc",
  "STL mesh triangle/vertex dump to closed-manifold edge & bounding-box QA": "ops-maker-stl-manifold-bounds",
  "STL bounding-box extents + expected build-plate to inch/mm scale QA": "ops-maker-stl-unit-scale-check",
  "Fabrication SVG file to hairline stroke-width & RGB cut/engrave QA": "ops-maker-svg-laser-color-layers",
  "HuggingFace TGI launch args to input/total token bounds lint": "sec-tgi-router-args-lint",
  "Raw reasoning-model traces JSONL to <think> overhead report": "sec-thinking-tag-strip-audit",
  "Messy SRT transcript to valid timed SRT captions": "srt-subtitle-clean",
  "SRT/WebVTT/ASS captions to converted file + reading-speed (CPS) audit": "subtitle-cps-vtt-convert"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
