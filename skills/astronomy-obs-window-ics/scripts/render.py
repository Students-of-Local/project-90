#!/usr/bin/env python3
"""Deterministic renderer for astronomy-obs-window-ics."""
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
  "astronomy-obs-window-ics": "astronomy-obs-window-ics",
  "battery-pack-config-calc": "battery-pack-config-calc",
  "beam-deflection-stress": "beam-deflection-stress",
  "chem-stoichiometry-balance": "chem-stoichiometry-balance",
  "dna-primer-tm-gc-check": "dna-primer-tm-gc-check",
  "geojson-rfc7946-lint": "geojson-rfc7946-lint",
  "gpx-track-elevation-stats": "gpx-track-elevation-stats",
  "hazmat-hmt-lookup": "hazmat-hmt-lookup",
  "iso6709-coord-convert": "iso6709-coord-convert",
  "link-budget-rf-calc": "link-budget-rf-calc",
  "netcdf-hdf5-meta-audit": "netcdf-hdf5-meta-audit",
  "nutrition-label-rounding": "nutrition-label-rounding",
  "onet-10882-record-interpret-test-data-parts": "onet-10882-record-interpret-test-data-parts",
  "onet-10885-identify-required-data-data-acquisition": "onet-10885-identify-required-data-data-acquisition",
  "onet-10902-develop-test-program-new-robots": "onet-10902-develop-test-program-new-robots",
  "onet-10903-perform-complex-calculations-part-analysis": "onet-10903-perform-complex-calculations-part-analysis",
  "onet-10905-analyze-data-research-conducted-detect": "onet-10905-analyze-data-research-conducted-detect",
  "onet-10906-report-experimental-results-writing-papers": "onet-10906-report-experimental-results-writing-papers",
  "onet-16321-analyze-environmental-impact-statements-transport": "onet-16321-analyze-environmental-impact-statements-transport",
  "onet-16324-write-technical-reports-publications-water": "onet-16324-write-technical-reports-publications-water"
}
REQ_FIELDS = {
  "astronomy-obs-window-ics": [
    "obs_spec"
  ],
  "battery-pack-config-calc": [
    "cell_mv",
    "cell_mah",
    "tgt_mv",
    "tgt_wh"
  ],
  "beam-deflection-stress": [
    "load_n",
    "span_mm",
    "mod_cm3",
    "max_mpa"
  ],
  "chem-stoichiometry-balance": [
    "mol_a",
    "mol_b",
    "coef_a",
    "coef_b",
    "coef_p"
  ],
  "dna-primer-tm-gc-check": [
    "len_bp",
    "gc_cnt",
    "clamp_3p"
  ],
  "geojson-rfc7946-lint": [
    "fc_spec"
  ],
  "gpx-track-elevation-stats": [
    "elevs_m",
    "dist_m",
    "dur_sec"
  ],
  "hazmat-hmt-lookup": [
    "un_num",
    "pkg_grp",
    "qty_kg",
    "lim_kg"
  ],
  "iso6709-coord-convert": [
    "iso_str"
  ],
  "link-budget-rf-calc": [
    "tx_dbm",
    "gain_db",
    "fspl_db",
    "rx_sens"
  ],
  "netcdf-hdf5-meta-audit": [
    "vars_cnt",
    "with_units",
    "with_coords"
  ],
  "nutrition-label-rounding": [
    "cal_raw",
    "fat_g_x10",
    "sod_mg"
  ],
  "onet-10882-record-interpret-test-data-parts": [
    "samples",
    "in_tol",
    "min_bps"
  ],
  "onet-10885-identify-required-data-data-acquisition": [
    "channels",
    "hz_rate",
    "sec_dur",
    "bytes_smp"
  ],
  "onet-10902-develop-test-program-new-robots": [
    "waypoints",
    "cycle_ms",
    "max_ms",
    "collisions"
  ],
  "onet-10903-perform-complex-calculations-part-analysis": [
    "vals",
    "scale"
  ],
  "onet-10905-analyze-data-research-conducted-detect": [
    "signal",
    "noise",
    "min_snr_x10"
  ],
  "onet-10906-report-experimental-results-writing-papers": [
    "trials",
    "replicated",
    "p_milli"
  ],
  "onet-16321-analyze-environmental-impact-statements-transport": [
    "noise_db",
    "cap_db",
    "wetland_m2"
  ],
  "onet-16324-write-technical-reports-publications-water": [
    "supply_ml",
    "demand_ml",
    "loss_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "astronomy-obs-window-ics": [
    "obs_spec"
  ],
  "battery-pack-config-calc": [
    "cell_mah",
    "cell_mv",
    "tgt_mv",
    "tgt_wh"
  ],
  "beam-deflection-stress": [
    "load_n",
    "max_mpa",
    "mod_cm3",
    "span_mm"
  ],
  "chem-stoichiometry-balance": [
    "coef_a",
    "coef_b",
    "coef_p",
    "mol_a",
    "mol_b"
  ],
  "dna-primer-tm-gc-check": [
    "clamp_3p",
    "gc_cnt",
    "len_bp"
  ],
  "geojson-rfc7946-lint": [
    "fc_spec"
  ],
  "gpx-track-elevation-stats": [
    "dist_m",
    "dur_sec",
    "elevs_m"
  ],
  "hazmat-hmt-lookup": [
    "lim_kg",
    "pkg_grp",
    "qty_kg",
    "un_num"
  ],
  "iso6709-coord-convert": [
    "iso_str"
  ],
  "link-budget-rf-calc": [
    "fspl_db",
    "gain_db",
    "rx_sens",
    "tx_dbm"
  ],
  "netcdf-hdf5-meta-audit": [
    "vars_cnt",
    "with_coords",
    "with_units"
  ],
  "nutrition-label-rounding": [
    "cal_raw",
    "fat_g_x10",
    "sod_mg"
  ],
  "onet-10882-record-interpret-test-data-parts": [
    "in_tol",
    "min_bps",
    "samples"
  ],
  "onet-10885-identify-required-data-data-acquisition": [
    "bytes_smp",
    "channels",
    "hz_rate",
    "sec_dur"
  ],
  "onet-10902-develop-test-program-new-robots": [
    "collisions",
    "cycle_ms",
    "max_ms",
    "waypoints"
  ],
  "onet-10903-perform-complex-calculations-part-analysis": [
    "scale",
    "vals"
  ],
  "onet-10905-analyze-data-research-conducted-detect": [
    "min_snr_x10",
    "noise",
    "signal"
  ],
  "onet-10906-report-experimental-results-writing-papers": [
    "p_milli",
    "replicated",
    "trials"
  ],
  "onet-16321-analyze-environmental-impact-statements-transport": [
    "cap_db",
    "noise_db",
    "wetland_m2"
  ],
  "onet-16324-write-technical-reports-publications-water": [
    "demand_ml",
    "loss_bps",
    "supply_ml"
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
        "obs_win": "astronomy-obs-window-ics",
        "bat_cfg": "battery-pack-config-calc",
        "beam_st": "beam-deflection-stress",
        "chem_st": "chem-stoichiometry-balance",
        "dna_prm": "dna-primer-tm-gc-check",
    }

    def fn_render_obs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["obs_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 500):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in s.split(";"):
            part = seg.strip()
            if not part or "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"lat", "lon", "min_alt", "night", "targets"}:
            return u.inv(tid, "bad_input")
        lat = u.csv_int(kv["lat"], -90, 90)
        lon = u.csv_int(kv["lon"], -180, 180)
        min_alt = u.csv_int(kv["min_alt"], 0, 89)
        ndt = u.parse_date(kv["night"])
        if None in (lat, lon, min_alt, ndt):
            return u.inv(tid, "bad_input")
        ymd = kv["night"].replace("-", "")
        tparts = [t.strip() for t in kv["targets"].split(",")]
        if not (1 <= len(tparts) <= 20):
            return u.inv(tid, "bad_input")
        seen = set()
        vis_items = []
        max_alt = None
        for tp in tparts:
            if tp.count("@") != 1 or tp.count("/") != 1:
                return u.inv(tid, "bad_input")
            name, coords = tp.split("@", 1)
            if not (1 <= len(name) <= 24) or name in seen:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-") for c in name):
                return u.inv(tid, "bad_input")
            ra_s, dec_s = coords.split("/", 1)
            ra = u.csv_int(ra_s, 0, 23)
            dec = u.csv_int(dec_s, -90, 90)
            if ra is None or dec is None:
                return u.inv(tid, "bad_input")
            seen.add(name)
            alt = 90 - abs(lat - dec)
            if max_alt is None or alt > max_alt:
                max_alt = alt
            if alt >= min_alt:
                vis_items.append((ra, name, alt))
        vis_items.sort(key=lambda x: (x[0], x[1]))
        vis_names = sorted(x[1] for x in vis_items)
        vevents = [
            f"BEGIN:VEVENT|DTSTART={ymd}T{ra:02d}0000Z|SUMMARY={nm}|ALT={alt}|END:VEVENT"
            for ra, nm, alt in vis_items
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "target_count": len(tparts),
            "visible_count": len(vis_items),
            "max_alt_deg": max_alt,
            "visible_targets": vis_names,
            "ics_vevents": vevents,
        }

    def fn_render_bat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cv = u.int_in(d["cell_mv"], 1000, 5000)
        ca = u.int_in(d["cell_mah"], 100, 50000)
        tv = u.int_in(d["tgt_mv"], 1000, 1000000)
        tw = u.int_in(d["tgt_wh"], 1, 10**6)
        if None in (cv, ca, tv, tw):
            return u.inv(tid, "bad_input")
        ser = (tv + cv - 1) // cv
        pack_mv = ser * cv
        str_wh_m = pack_mv * ca
        par = (tw * 10**6 + str_wh_m - 1) // str_wh_m
        tot_cells = ser * par
        return {
            "task_id": tid,
            "status": "valid",
            "series": ser,
            "parallel": par,
            "total_cells": tot_cells,
            "pack_mv": pack_mv,
        }

    def fn_render_beam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["load_n"], 1, 10**8)
        sp = u.int_in(d["span_mm"], 100, 100000)
        md = u.int_in(d["mod_cm3"], 1, 10**6)
        mx = u.int_in(d["max_mpa"], 1, 5000)
        if None in (ld, sp, md, mx):
            return u.inv(tid, "bad_input")
        mom_nm = u.div_he(ld * sp, 4000)
        stress = u.div_he(mom_nm, md)
        return {
            "task_id": tid,
            "status": "valid",
            "moment_nm": mom_nm,
            "stress_mpa": stress,
            "safe": stress <= mx,
        }

    def fn_render_chem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ma = u.int_in(d["mol_a"], 1, 10**6)
        mb = u.int_in(d["mol_b"], 1, 10**6)
        ca = u.int_in(d["coef_a"], 1, 20)
        cb = u.int_in(d["coef_b"], 1, 20)
        cp = u.int_in(d["coef_p"], 1, 20)
        if None in (ma, mb, ca, cb, cp):
            return u.inv(tid, "bad_input")
        ra = ma * cb
        rb = mb * ca
        if ra < rb:
            lim = "A"
            prod = u.div_he(ma * cp, ca)
        elif rb < ra:
            lim = "B"
            prod = u.div_he(mb * cp, cb)
        else:
            lim = "stoich"
            prod = u.div_he(ma * cp, ca)
        return {
            "task_id": tid,
            "status": "valid",
            "limiting": lim,
            "prod_mol": prod,
        }

    def fn_render_dna(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["len_bp"], 10, 60)
        gc = u.int_in(d["gc_cnt"], 0, 60)
        cl = d["clamp_3p"]
        if ln is None or gc is None or gc > ln or not isinstance(cl, bool):
            return u.inv(tid, "bad_input")
        at = ln - gc
        tm = 4 * gc + 2 * at
        gc_pct = u.div_he(gc * 100, ln)
        ok = (18 <= ln <= 25) and (40 <= gc_pct <= 60) and cl
        return {
            "task_id": tid,
            "status": "valid",
            "gc_pct": gc_pct,
            "tm_c": tm,
            "primer_ok": ok,
        }

    RENDER_FNS = {
        "astronomy-obs-window-ics": fn_render_obs,
        "battery-pack-config-calc": fn_render_bat,
        "beam-deflection-stress": fn_render_beam,
        "chem-stoichiometry-balance": fn_render_chem,
        "dna-primer-tm-gc-check": fn_render_dna,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "geo_lnt": "geojson-rfc7946-lint",
        "gpx_elv": "gpx-track-elevation-stats",
        "hzm_lkp": "hazmat-hmt-lookup",
        "iso_crd": "iso6709-coord-convert",
        "rf_link": "link-budget-rf-calc",
    }

    def fn_render_geo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["fc_spec"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _dec_e4(tok):
            s = tok.strip()
            if not s:
                return None
            neg = s[0] == "-"
            if neg or s[0] == "+":
                s = s[1:]
            if not s:
                return None
            if "." in s:
                a, b = s.split(".", 1)
                if not (u.digits(a) and u.digits(b)) or len(b) > 4:
                    return None
                val = int(a) * 10000 + int(b.ljust(4, "0"))
            else:
                if not u.digits(s):
                    return None
                val = int(s) * 10000
            return -val if neg else val

        feats = [f.strip() for f in raw.split("||")]
        if not feats or any(not f for f in feats):
            return u.inv(tid, "bad_geojson")
        ring_cnt = 0
        bad_w = 0
        unclosed = 0
        out_wgs = 0
        bbox_bad = 0
        g_minx = g_miny = g_maxx = g_maxy = None
        for feat in feats:
            segs = [p.strip() for p in feat.split("|")]
            if len(segs) < 2 or not segs[0]:
                return u.inv(tid, "bad_geojson")
            f_minx = f_miny = f_maxx = f_maxy = None
            decl_bbox = None
            has_ring = False
            for seg in segs[1:]:
                if "=" not in seg:
                    return u.inv(tid, "bad_geojson")
                k, v = seg.split("=", 1)
                if k in ("ext", "hole"):
                    pts = []
                    for pair in v.split(";"):
                        xy = pair.split(",")
                        if len(xy) != 2:
                            return u.inv(tid, "bad_geojson")
                        xe, ye = _dec_e4(xy[0]), _dec_e4(xy[1])
                        if xe is None or ye is None:
                            return u.inv(tid, "bad_geojson")
                        pts.append((xe, ye))
                        if xe < -1800000 or xe > 1800000 or ye < -900000 or ye > 900000:
                            out_wgs += 1
                        f_minx = xe if f_minx is None or xe < f_minx else f_minx
                        f_maxx = xe if f_maxx is None or xe > f_maxx else f_maxx
                        f_miny = ye if f_miny is None or ye < f_miny else f_miny
                        f_maxy = ye if f_maxy is None or ye > f_maxy else f_maxy
                    if not pts:
                        return u.inv(tid, "bad_geojson")
                    has_ring = True
                    ring_cnt += 1
                    if len(pts) < 4 or pts[0] != pts[-1]:
                        unclosed += 1
                    else:
                        s2 = 0
                        for i in range(len(pts) - 1):
                            s2 += pts[i][0] * pts[i + 1][1] - pts[i + 1][0] * pts[i][1]
                        if (k == "ext" and s2 <= 0) or (k == "hole" and s2 >= 0):
                            bad_w += 1
                elif k == "bbox":
                    bparts = v.split(",")
                    if len(bparts) != 4:
                        return u.inv(tid, "bad_geojson")
                    bvals = [_dec_e4(bp) for bp in bparts]
                    if any(x is None for x in bvals):
                        return u.inv(tid, "bad_geojson")
                    decl_bbox = bvals
                else:
                    return u.inv(tid, "bad_geojson")
            if not has_ring:
                return u.inv(tid, "bad_geojson")
            if decl_bbox is not None and decl_bbox != [f_minx, f_miny, f_maxx, f_maxy]:
                bbox_bad += 1
            g_minx = f_minx if g_minx is None or f_minx < g_minx else g_minx
            g_miny = f_miny if g_miny is None or f_miny < g_miny else g_miny
            g_maxx = f_maxx if g_maxx is None or f_maxx > g_maxx else g_maxx
            g_maxy = f_maxy if g_maxy is None or f_maxy > g_maxy else g_maxy

        out = {
            "task_id": tid,
            "status": "valid",
            "feature_count": len(feats),
            "ring_count": ring_cnt,
            "bad_winding": bad_w,
            "unclosed_rings": unclosed,
            "out_wgs84": out_wgs,
            "bbox_mismatch": bbox_bad,
            "bbox_e4": [g_minx, g_miny, g_maxx, g_maxy],
            "rfc7946_ok": bad_w == 0 and unclosed == 0 and out_wgs == 0 and bbox_bad == 0,
        }
        return out

    def fn_render_gpx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ev = d["elevs_m"]
        dm = u.int_in(d["dist_m"], 100, 10**7)
        ds = u.int_in(d["dur_sec"], 10, 10**6)
        if dm is None or ds is None or not isinstance(ev, list) or not (2 <= len(ev) <= 40):
            return u.inv(tid, "bad_input")
        vals = []
        for x in ev:
            xi = u.int_in(x, -500, 9000)
            if xi is None:
                return u.inv(tid, "bad_input")
            vals.append(xi)
        gain = sum(max(0, vals[i] - vals[i - 1]) for i in range(1, len(vals)))
        pace = u.div_he(ds * 1000, dm)
        return {
            "task_id": tid,
            "status": "valid",
            "elev_gain_m": gain,
            "max_elev_m": max(vals),
            "pace_sec_km": pace,
        }

    def fn_render_hzm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["un_num"], 1000, 3999)
        pg = u.int_in(d["pkg_grp"], 1, 3)
        qk = u.int_in(d["qty_kg"], 1, 100000)
        lk = u.int_in(d["lim_kg"], 1, 100000)
        if None in (un, pg, qk, lk):
            return u.inv(tid, "bad_input")
        sev = {1: "high", 2: "medium", 3: "minor"}[pg]
        return {
            "task_id": tid,
            "status": "valid",
            "un_num": un,
            "danger_level": sev,
            "air_allowed": qk <= lk,
        }

    def fn_render_iso(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["iso_str"], 60)
        if raw is None or not raw.endswith("/") or len(raw) < 8:
            return u.inv(tid, "bad_iso6709")
        body = raw[:-1]
        if body[0] not in ("+", "-"):
            return u.inv(tid, "bad_iso6709")
        parts = []
        cur = body[0]
        for ch in body[1:]:
            if ch in ("+", "-"):
                parts.append(cur)
                cur = ch
            else:
                cur += ch
        parts.append(cur)
        if len(parts) not in (2, 3):
            return u.inv(tid, "bad_iso6709")

        def _parse_axis(tok, deg_len, max_deg):
            sgn = -1 if tok[0] == "-" else 1
            num = tok[1:]
            if "." in num:
                ip, fp = num.split(".", 1)
                if not (u.digits(ip) and u.digits(fp)) or len(fp) > 6:
                    return None
                fnum, fden = int(fp), 10 ** len(fp)
            else:
                if not u.digits(num):
                    return None
                ip, fnum, fden = num, 0, 1
            if len(ip) == deg_len:
                dv = int(ip)
                e6 = dv * 1000000 + u.div_he(fnum * 1000000, fden)
            elif len(ip) == deg_len + 2:
                dv, mv = int(ip[:deg_len]), int(ip[deg_len:])
                if mv >= 60:
                    return None
                e6 = dv * 1000000 + u.div_he((mv * fden + fnum) * 1000000, 60 * fden)
            elif len(ip) == deg_len + 4:
                dv, mv, sv = int(ip[:deg_len]), int(ip[deg_len:deg_len + 2]), int(ip[deg_len + 2:])
                if mv >= 60 or sv >= 60:
                    return None
                e6 = dv * 1000000 + u.div_he(((mv * 60 + sv) * fden + fnum) * 1000000, 3600 * fden)
            else:
                return None
            if e6 > max_deg * 1000000:
                return None
            return sgn * e6

        lat_e6 = _parse_axis(parts[0], 2, 90)
        lon_e6 = _parse_axis(parts[1], 3, 180)
        if lat_e6 is None or lon_e6 is None:
            return u.inv(tid, "bad_iso6709")
        has_alt = len(parts) == 3
        alt_m = 0
        if has_alt:
            at = parts[2]
            asgn = -1 if at[0] == "-" else 1
            ab = at[1:]
            if "." in ab:
                ai, af = ab.split(".", 1)
                if not (u.digits(ai) and u.digits(af)) or len(af) > 4:
                    return u.inv(tid, "bad_iso6709")
                alt_m = asgn * u.div_he(int(ai) * (10 ** len(af)) + int(af), 10 ** len(af))
            else:
                if not u.digits(ab):
                    return u.inv(tid, "bad_iso6709")
                alt_m = asgn * int(ab)
            if not (-12000 <= alt_m <= 100000):
                return u.inv(tid, "bad_iso6709")

        out = {
            "task_id": tid,
            "status": "valid",
            "lat_e6": lat_e6,
            "lon_e6": lon_e6,
            "alt_m": alt_m,
            "has_alt": has_alt,
            "geojson_type": "Point",
            "geojson_coords_e6": [lon_e6, lat_e6],
        }
        return out

    def fn_render_rfl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tx = u.int_in(d["tx_dbm"], -30, 60)
        gn = u.int_in(d["gain_db"], 0, 80)
        fs = u.int_in(d["fspl_db"], 20, 220)
        rs = u.int_in(d["rx_sens"], -140, -30)
        if None in (tx, gn, fs, rs):
            return u.inv(tid, "bad_input")
        rx = tx + gn - fs
        margin = rx - rs
        return {
            "task_id": tid,
            "status": "valid",
            "rx_dbm": rx,
            "fade_margin_db": margin,
            "link_up": margin >= 10,
        }

    RENDER_FNS = {
        "geojson-rfc7946-lint": fn_render_geo,
        "gpx-track-elevation-stats": fn_render_gpx,
        "hazmat-hmt-lookup": fn_render_hzm,
        "iso6709-coord-convert": fn_render_iso,
        "link-budget-rf-calc": fn_render_rfl,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "nc_meta": "netcdf-hdf5-meta-audit",
        "nut_rnd": "nutrition-label-rounding",
        "tst_dat": "onet-10882-record-interpret-test-data-parts",
        "daq_pln": "onet-10885-identify-required-data-data-acquisition",
        "rob_prg": "onet-10902-develop-test-program-new-robots",
    }

    def fn_render_ncm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.int_in(d["vars_cnt"], 1, 10000)
        wu = u.int_in(d["with_units"], 0, 10000)
        wc = u.int_in(d["with_coords"], 0, 10000)
        if None in (vc, wu, wc) or wu > vc or wc > vc:
            return u.inv(tid, "bad_input")
        miss_u = vc - wu
        miss_c = vc - wc
        return {
            "task_id": tid,
            "status": "valid",
            "missing_units": miss_u,
            "missing_coords": miss_c,
            "cf_valid": miss_u == 0 and miss_c == 0,
        }

    def fn_render_nut(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["cal_raw"], 0, 5000)
        ft = u.int_in(d["fat_g_x10"], 0, 2000)
        sd = u.int_in(d["sod_mg"], 0, 10000)
        if None in (cl, ft, sd):
            return u.inv(tid, "bad_input")
        if cl < 5:
            cal_lbl = 0
        elif cl <= 50:
            cal_lbl = u.div_he(cl, 5) * 5
        else:
            cal_lbl = u.div_he(cl, 10) * 10
        if sd < 5:
            sod_lbl = 0
        elif sd <= 140:
            sod_lbl = u.div_he(sd, 5) * 5
        else:
            sod_lbl = u.div_he(sd, 10) * 10
        fat_lbl_x10 = 0 if ft < 5 else (u.div_he(ft, 5) * 5 if ft < 50 else u.div_he(ft, 10) * 10)
        return {
            "task_id": tid,
            "status": "valid",
            "cal_label": cal_lbl,
            "fat_x10_label": fat_lbl_x10,
            "sod_label": sod_lbl,
        }

    def fn_render_tdat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["samples"], 1, 10**6)
        it = u.int_in(d["in_tol"], 0, 10**6)
        mb = u.int_in(d["min_bps"], 0, 10000)
        if None in (sm, it, mb) or it > sm:
            return u.inv(tid, "bad_input")
        yp = u.div_he(it * 10000, sm)
        return {
            "task_id": tid,
            "status": "valid",
            "out_of_tol": sm - it,
            "yield_bps": yp,
            "lot_pass": yp >= mb,
        }

    def fn_render_daq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["channels"], 1, 1024)
        hz = u.int_in(d["hz_rate"], 1, 10**6)
        sd = u.int_in(d["sec_dur"], 1, 86400)
        bs = u.int_in(d["bytes_smp"], 1, 16)
        if None in (ch, hz, sd, bs):
            return u.inv(tid, "bad_input")
        tot_b = ch * hz * sd * bs
        kib = (tot_b + 1023) // 1024
        return {
            "task_id": tid,
            "status": "valid",
            "total_bytes": tot_b,
            "size_kib": kib,
        }

    def fn_render_rprg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wp = u.int_in(d["waypoints"], 1, 10000)
        cm = u.int_in(d["cycle_ms"], 1, 10**6)
        mm = u.int_in(d["max_ms"], 1, 10**6)
        cl = u.int_in(d["collisions"], 0, 1000)
        if None in (wp, cm, mm, cl):
            return u.inv(tid, "bad_input")
        ms_wp = u.div_he(cm, wp)
        return {
            "task_id": tid,
            "status": "valid",
            "ms_per_wp": ms_wp,
            "slack_ms": mm - cm,
            "qualified": cm <= mm and cl == 0,
        }

    RENDER_FNS = {
        "netcdf-hdf5-meta-audit": fn_render_ncm,
        "nutrition-label-rounding": fn_render_nut,
        "onet-10882-record-interpret-test-data-parts": fn_render_tdat,
        "onet-10885-identify-required-data-data-acquisition": fn_render_daq,
        "onet-10902-develop-test-program-new-robots": fn_render_rprg,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "cmp_cal": "onet-10903-perform-complex-calculations-part-analysis",
        "phy_dat": "onet-10905-analyze-data-research-conducted-detect",
        "exp_rpt": "onet-10906-report-experimental-results-writing-papers",
        "eis_trn": "onet-16321-analyze-environmental-impact-statements-transport",
        "wat_rpt": "onet-16324-write-technical-reports-publications-water",
    }

    def fn_render_ccal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = d["vals"]
        sc = u.int_in(d["scale"], 1, 10000)
        if sc is None or not isinstance(vs, list) or not (1 <= len(vs) <= 40):
            return u.inv(tid, "bad_input")
        nums = []
        for x in vs:
            xi = u.int_in(x, -10**6, 10**6)
            if xi is None:
                return u.inv(tid, "bad_input")
            nums.append(xi)
        s = sum(nums)
        return {
            "task_id": tid,
            "status": "valid",
            "cnt": len(nums),
            "scaled_sum": s * sc,
            "mean_scaled": u.div_he(s * sc, len(nums)),
        }

    def fn_render_pdat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sg = u.int_in(d["signal"], 0, 10**8)
        ns = u.int_in(d["noise"], 1, 10**8)
        ms = u.int_in(d["min_snr_x10"], 1, 10000)
        if None in (sg, ns, ms):
            return u.inv(tid, "bad_input")
        snr = u.div_he(sg * 10, ns)
        return {
            "task_id": tid,
            "status": "valid",
            "snr_x10": snr,
            "detected": snr >= ms,
        }

    def fn_render_erpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trials"], 1, 10000)
        rp = u.int_in(d["replicated"], 0, 10000)
        pm = u.int_in(d["p_milli"], 0, 1000)
        if None in (tr, rp, pm) or rp > tr:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rp * 10000, tr)
        return {
            "task_id": tid,
            "status": "valid",
            "rep_bps": rbps,
            "sig": pm <= 50,
            "publishable": pm <= 50 and rbps >= 8000,
        }

    def fn_render_eis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nd = u.int_in(d["noise_db"], 20, 140)
        cd = u.int_in(d["cap_db"], 20, 140)
        wm = u.int_in(d["wetland_m2"], 0, 10**7)
        if None in (nd, cd, wm):
            return u.inv(tid, "bad_input")
        ex = max(0, nd - cd)
        return {
            "task_id": tid,
            "status": "valid",
            "noise_excess_db": ex,
            "mitigation_req": ex > 0 or wm > 0,
        }

    def fn_render_wat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["supply_ml"], 1, 10**9)
        dm = u.int_in(d["demand_ml"], 0, 10**9)
        lb = u.int_in(d["loss_bps"], 0, 9000)
        if None in (sp, dm, lb):
            return u.inv(tid, "bad_input")
        loss = u.div_he(sp * lb, 10000)
        net_s = sp - loss
        return {
            "task_id": tid,
            "status": "valid",
            "loss_ml": loss,
            "net_supply_ml": net_s,
            "surplus_ml": net_s - dm,
            "adequate": net_s >= dm,
        }

    RENDER_FNS = {
        "onet-10903-perform-complex-calculations-part-analysis": fn_render_ccal,
        "onet-10905-analyze-data-research-conducted-detect": fn_render_pdat,
        "onet-10906-report-experimental-results-writing-papers": fn_render_erpt,
        "onet-16321-analyze-environmental-impact-statements-transport": fn_render_eis,
        "onet-16324-write-technical-reports-publications-water": fn_render_wat,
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
