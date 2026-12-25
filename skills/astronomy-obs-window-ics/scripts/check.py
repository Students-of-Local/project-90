#!/usr/bin/env python3
"""Clean-room independent verifier for astronomy-obs-window-ics."""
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

    def fn_check_obs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["obs_spec"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 500:
            return u.inv(tid, "bad_input")
        fields = {}
        for chunk in body.split(";"):
            item = chunk.strip()
            eq_pos = item.find("=")
            if eq_pos <= 0:
                return u.inv(tid, "bad_input")
            key = item[:eq_pos].strip()
            val = item[eq_pos + 1:].strip()
            if not key or not val or key in fields:
                return u.inv(tid, "bad_input")
            fields[key] = val
        if len(fields) != 5 or not all(k in fields for k in ("lat", "lon", "min_alt", "night", "targets")):
            return u.inv(tid, "bad_input")
        lat = u.csv_int(fields["lat"], -90, 90)
        lon = u.csv_int(fields["lon"], -180, 180)
        ma = u.csv_int(fields["min_alt"], 0, 89)
        dt = u.parse_date(fields["night"])
        if any(x is None for x in (lat, lon, ma, dt)):
            return u.inv(tid, "bad_input")
        ymd = f"{dt.year:04d}{dt.month:02d}{dt.day:02d}"
        raw_targets = fields["targets"].split(",")
        if len(raw_targets) < 1 or len(raw_targets) > 20:
            return u.inv(tid, "bad_input")
        names_used = set()
        kept = []
        peak = None
        for rt in raw_targets:
            tok = rt.strip()
            at_i = tok.find("@")
            sl_i = tok.find("/")
            if at_i <= 0 or sl_i <= at_i + 1 or tok.find("@", at_i + 1) != -1 or tok.find("/", sl_i + 1) != -1:
                return u.inv(tid, "bad_input")
            nm = tok[:at_i]
            if len(nm) > 24 or nm in names_used:
                return u.inv(tid, "bad_input")
            for c in nm:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                    return u.inv(tid, "bad_input")
            ra = u.csv_int(tok[at_i + 1:sl_i], 0, 23)
            dec = u.csv_int(tok[sl_i + 1:], -90, 90)
            if ra is None or dec is None:
                return u.inv(tid, "bad_input")
            names_used.add(nm)
            diff = lat - dec if lat >= dec else dec - lat
            alt = 90 - diff
            if peak is None or alt > peak:
                peak = alt
            if alt >= ma:
                kept.append((ra, nm, alt))
        kept.sort(key=lambda t: (t[0], t[1]))
        evs = []
        for ra, nm, alt in kept:
            hh = "0" + str(ra) if ra < 10 else str(ra)
            evs.append("BEGIN:VEVENT|DTSTART=" + ymd + "T" + hh + "0000Z|SUMMARY=" + nm + "|ALT=" + str(alt) + "|END:VEVENT")
        return {
            "task_id": tid,
            "status": "valid",
            "target_count": len(raw_targets),
            "visible_count": len(kept),
            "max_alt_deg": peak,
            "visible_targets": sorted(t[1] for t in kept),
            "ics_vevents": evs,
        }

    def fn_check_bat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["cell_mv"], 1000, 5000)
        a = u.int_in(d["cell_mah"], 100, 50000)
        tv = u.int_in(d["tgt_mv"], 1000, 1000000)
        tw = u.int_in(d["tgt_wh"], 1, 10**6)
        if any(x is None for x in (v, a, tv, tw)):
            return u.inv(tid, "bad_input")
        q1, r1 = divmod(tv, v)
        ns = q1 + (1 if r1 else 0)
        mv = ns * v
        den = mv * a
        q2, r2 = divmod(tw * 1000000, den)
        np = q2 + (1 if r2 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "series": ns,
            "parallel": np,
            "total_cells": ns * np,
            "pack_mv": mv,
        }

    def fn_check_beam(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["load_n"], 1, 10**8)
        l = u.int_in(d["span_mm"], 100, 100000)
        s = u.int_in(d["mod_cm3"], 1, 10**6)
        cap = u.int_in(d["max_mpa"], 1, 5000)
        if any(v is None for v in (p, l, s, cap)):
            return u.inv(tid, "bad_input")
        m = rhe(p * l, 4000)
        sig = rhe(m, s)
        return {
            "task_id": tid,
            "status": "valid",
            "moment_nm": m,
            "stress_mpa": sig,
            "safe": sig <= cap,
        }

    def fn_check_chem(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["mol_a"], 1, 10**6)
        b = u.int_in(d["mol_b"], 1, 10**6)
        ka = u.int_in(d["coef_a"], 1, 20)
        kb = u.int_in(d["coef_b"], 1, 20)
        kp = u.int_in(d["coef_p"], 1, 20)
        if any(x is None for x in (a, b, ka, kb, kp)):
            return u.inv(tid, "bad_input")
        lhs = a * kb
        rhs = b * ka
        if lhs == rhs:
            who, out = "stoich", he(a * kp, ka)
        elif lhs < rhs:
            who, out = "A", he(a * kp, ka)
        else:
            who, out = "B", he(b * kp, kb)
        return {
            "task_id": tid,
            "status": "valid",
            "limiting": who,
            "prod_mol": out,
        }

    def fn_check_dna(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["len_bp"], 10, 60)
        g = u.int_in(d["gc_cnt"], 0, 60)
        c = d["clamp_3p"]
        if n is None or g is None or g > n or type(c) is not bool:
            return u.inv(tid, "bad_input")
        temp = 2 * n + 2 * g
        pct = rhe(g * 100, n)
        good = c and (18 <= n <= 25) and (40 <= pct <= 60)
        return {
            "task_id": tid,
            "status": "valid",
            "gc_pct": pct,
            "tm_c": temp,
            "primer_ok": good,
        }

    CHECK_FNS = {
        "astronomy-obs-window-ics": fn_check_obs,
        "battery-pack-config-calc": fn_check_bat,
        "beam-deflection-stress": fn_check_beam,
        "chem-stoichiometry-balance": fn_check_chem,
        "dna-primer-tm-gc-check": fn_check_dna,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "geo_lnt": "geojson-rfc7946-lint",
        "gpx_elv": "gpx-track-elevation-stats",
        "hzm_lkp": "hazmat-hmt-lookup",
        "iso_crd": "iso6709-coord-convert",
        "rf_link": "link-budget-rf-calc",
    }

    def fn_check_geo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["fc_spec"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")

        def parse_e4(s):
            s = s.strip()
            if not s:
                return None
            sgn = -1 if s[0] == "-" else 1
            body = s[1:] if s[0] in ("+", "-") else s
            if not body:
                return None
            dot = body.find(".")
            if dot == -1:
                if not u.digits(body):
                    return None
                return sgn * int(body) * 10000
            if "." in body[dot + 1:]:
                return None
            hi, lo = body[:dot], body[dot + 1:]
            if not (u.digits(hi) and u.digits(lo)) or len(lo) > 4:
                return None
            scale = 10 ** (4 - len(lo))
            return sgn * (int(hi) * 10000 + int(lo) * scale)

        fc_list = txt.split("||")
        if any(not x.strip() for x in fc_list):
            return u.inv(tid, "bad_geojson")
        rc = bw = uc = ow = bm = 0
        xs_all = []
        ys_all = []
        for item in fc_list:
            parts = [p.strip() for p in item.split("|")]
            if len(parts) < 2 or not parts[0]:
                return u.inv(tid, "bad_geojson")
            fxs = []
            fys = []
            db = None
            seen_r = False
            for seg in parts[1:]:
                eq = seg.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_geojson")
                tag, val = seg[:eq], seg[eq + 1:]
                if tag == "ext" or tag == "hole":
                    coords = []
                    for pt in val.split(";"):
                        cm = pt.find(",")
                        if cm <= 0 or "," in pt[cm + 1:]:
                            return u.inv(tid, "bad_geojson")
                        xv, yv = parse_e4(pt[:cm]), parse_e4(pt[cm + 1:])
                        if xv is None or yv is None:
                            return u.inv(tid, "bad_geojson")
                        coords.append((xv, yv))
                        fxs.append(xv)
                        fys.append(yv)
                        if xv < -1800000 or xv > 1800000 or yv < -900000 or yv > 900000:
                            ow += 1
                    seen_r = True
                    rc += 1
                    if len(coords) < 4 or coords[0] != coords[-1]:
                        uc += 1
                    else:
                        area2 = sum(coords[i][0] * coords[i + 1][1] - coords[i + 1][0] * coords[i][1] for i in range(len(coords) - 1))
                        if tag == "ext" and area2 <= 0:
                            bw += 1
                        elif tag == "hole" and area2 >= 0:
                            bw += 1
                elif tag == "bbox":
                    bs = val.split(",")
                    if len(bs) != 4:
                        return u.inv(tid, "bad_geojson")
                    bv = [parse_e4(z) for z in bs]
                    if any(z is None for z in bv):
                        return u.inv(tid, "bad_geojson")
                    db = bv
                else:
                    return u.inv(tid, "bad_geojson")
            if not seen_r:
                return u.inv(tid, "bad_geojson")
            fb = [min(fxs), min(fys), max(fxs), max(fys)]
            if db is not None and db != fb:
                bm += 1
            xs_all.extend(fxs)
            ys_all.extend(fys)
        return {
            "task_id": tid,
            "status": "valid",
            "feature_count": len(fc_list),
            "ring_count": rc,
            "bad_winding": bw,
            "unclosed_rings": uc,
            "out_wgs84": ow,
            "bbox_mismatch": bm,
            "bbox_e4": [min(xs_all), min(ys_all), max(xs_all), max(ys_all)],
            "rfc7946_ok": (bw == 0) and (uc == 0) and (ow == 0) and (bm == 0),
        }

    def fn_check_gpx(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["elevs_m"]
        dist = u.int_in(d["dist_m"], 100, 10**7)
        sec = u.int_in(d["dur_sec"], 10, 10**6)
        if dist is None or sec is None or type(seq) is not list or len(seq) < 2 or len(seq) > 40:
            return u.inv(tid, "bad_input")
        pts = []
        for item in seq:
            v = u.int_in(item, -500, 9000)
            if v is None:
                return u.inv(tid, "bad_input")
            pts.append(v)
        climb = 0
        hi = pts[0]
        for i in range(1, len(pts)):
            if pts[i] > pts[i - 1]:
                climb += pts[i] - pts[i - 1]
            if pts[i] > hi:
                hi = pts[i]
        return {
            "task_id": tid,
            "status": "valid",
            "elev_gain_m": climb,
            "max_elev_m": hi,
            "pace_sec_km": rhe(sec * 1000, dist),
        }

    def fn_check_hzm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        code = u.int_in(d["un_num"], 1000, 3999)
        grp = u.int_in(d["pkg_grp"], 1, 3)
        qty = u.int_in(d["qty_kg"], 1, 100000)
        cap = u.int_in(d["lim_kg"], 1, 100000)
        if any(x is None for x in (code, grp, qty, cap)):
            return u.inv(tid, "bad_input")
        lvl = "high" if grp == 1 else ("medium" if grp == 2 else "minor")
        return {
            "task_id": tid,
            "status": "valid",
            "un_num": code,
            "danger_level": lvl,
            "air_allowed": qty <= cap,
        }

    def fn_check_iso(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.str_id(d["iso_str"], 60)
        if s is None or len(s) < 8 or s[-1] != "/" or s[0] not in ("+", "-"):
            return u.inv(tid, "bad_iso6709")
        core = s[:-1]
        idxs = [i for i, ch in enumerate(core) if ch in ("+", "-")]
        if len(idxs) not in (2, 3) or idxs[0] != 0:
            return u.inv(tid, "bad_iso6709")
        segs = [core[idxs[i]:(idxs[i + 1] if i + 1 < len(idxs) else len(core))] for i in range(len(idxs))]

        def dec_coord(seg, dlen, cap):
            neg = seg[0] == "-"
            b = seg[1:]
            dot = b.find(".")
            if dot != -1:
                if "." in b[dot + 1:]:
                    return None
                ip, fp = b[:dot], b[dot + 1:]
                if not (u.digits(ip) and u.digits(fp)) or len(fp) > 6:
                    return None
                fn, fd = int(fp), 10 ** len(fp)
            else:
                if not u.digits(b):
                    return None
                ip, fn, fd = b, 0, 1
            n = len(ip)
            if n == dlen:
                mag = int(ip) * 1000000 + he(fn * 1000000, fd)
            elif n == dlen + 2:
                deg, mn = int(ip[:dlen]), int(ip[dlen:])
                if mn > 59:
                    return None
                mag = deg * 1000000 + he((mn * fd + fn) * 1000000, 60 * fd)
            elif n == dlen + 4:
                deg, mn, sc = int(ip[:dlen]), int(ip[dlen:dlen + 2]), int(ip[dlen + 2:])
                if mn > 59 or sc > 59:
                    return None
                mag = deg * 1000000 + he(((mn * 60 + sc) * fd + fn) * 1000000, 3600 * fd)
            else:
                return None
            if mag > cap * 1000000:
                return None
            return -mag if neg else mag

        la = dec_coord(segs[0], 2, 90)
        lo = dec_coord(segs[1], 3, 180)
        if la is None or lo is None:
            return u.inv(tid, "bad_iso6709")
        alt = 0
        ha = len(segs) == 3
        if ha:
            neg = segs[2][0] == "-"
            ab = segs[2][1:]
            dot = ab.find(".")
            if dot != -1:
                if "." in ab[dot + 1:]:
                    return u.inv(tid, "bad_iso6709")
                ai, af = ab[:dot], ab[dot + 1:]
                if not (u.digits(ai) and u.digits(af)) or len(af) > 4:
                    return u.inv(tid, "bad_iso6709")
                p10 = 10 ** len(af)
                am = he(int(ai) * p10 + int(af), p10)
            else:
                if not u.digits(ab):
                    return u.inv(tid, "bad_iso6709")
                am = int(ab)
            alt = -am if neg else am
            if alt < -12000 or alt > 100000:
                return u.inv(tid, "bad_iso6709")
        return {
            "task_id": tid,
            "status": "valid",
            "lat_e6": la,
            "lon_e6": lo,
            "alt_m": alt,
            "has_alt": ha,
            "geojson_type": "Point",
            "geojson_coords_e6": [lo, la],
        }

    def fn_check_rfl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["tx_dbm"], -30, 60)
        g = u.int_in(d["gain_db"], 0, 80)
        l = u.int_in(d["fspl_db"], 20, 220)
        s = u.int_in(d["rx_sens"], -140, -30)
        if any(x is None for x in (p, g, l, s)):
            return u.inv(tid, "bad_input")
        prx = p + g - l
        m = prx - s
        return {
            "task_id": tid,
            "status": "valid",
            "rx_dbm": prx,
            "fade_margin_db": m,
            "link_up": m >= 10,
        }

    CHECK_FNS = {
        "geojson-rfc7946-lint": fn_check_geo,
        "gpx-track-elevation-stats": fn_check_gpx,
        "hazmat-hmt-lookup": fn_check_hzm,
        "iso6709-coord-convert": fn_check_iso,
        "link-budget-rf-calc": fn_check_rfl,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "nc_meta": "netcdf-hdf5-meta-audit",
        "nut_rnd": "nutrition-label-rounding",
        "tst_dat": "onet-10882-record-interpret-test-data-parts",
        "daq_pln": "onet-10885-identify-required-data-data-acquisition",
        "rob_prg": "onet-10902-develop-test-program-new-robots",
    }

    def fn_check_ncm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["vars_cnt"], 1, 10000)
        a = u.int_in(d["with_units"], 0, 10000)
        b = u.int_in(d["with_coords"], 0, 10000)
        if any(x is None for x in (n, a, b)) or a > n or b > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "missing_units": n - a,
            "missing_coords": n - b,
            "cf_valid": (a == n) and (b == n),
        }

    def fn_check_nut(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cal_raw"], 0, 5000)
        f = u.int_in(d["fat_g_x10"], 0, 2000)
        s = u.int_in(d["sod_mg"], 0, 10000)
        if any(v is None for v in (c, f, s)):
            return u.inv(tid, "bad_input")
        rc = 0 if c < 5 else (5 * rhe(c, 5) if c <= 50 else 10 * rhe(c, 10))
        rs = 0 if s < 5 else (5 * rhe(s, 5) if s <= 140 else 10 * rhe(s, 10))
        rf = 0 if f < 5 else (5 * rhe(f, 5) if f < 50 else 10 * rhe(f, 10))
        return {
            "task_id": tid,
            "status": "valid",
            "cal_label": rc,
            "fat_x10_label": rf,
            "sod_label": rs,
        }

    def fn_check_tdat(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["samples"], 1, 10**6)
        ok = u.int_in(d["in_tol"], 0, 10**6)
        fl = u.int_in(d["min_bps"], 0, 10000)
        if any(x is None for x in (n, ok, fl)) or ok > n:
            return u.inv(tid, "bad_input")
        bps = he(ok * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "out_of_tol": n - ok,
            "yield_bps": bps,
            "lot_pass": bps >= fl,
        }

    def fn_check_daq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["channels"], 1, 1024)
        r = u.int_in(d["hz_rate"], 1, 10**6)
        t = u.int_in(d["sec_dur"], 1, 86400)
        b = u.int_in(d["bytes_smp"], 1, 16)
        if any(v is None for v in (c, r, t, b)):
            return u.inv(tid, "bad_input")
        n = c * r * t * b
        q, rem = divmod(n, 1024)
        return {
            "task_id": tid,
            "status": "valid",
            "total_bytes": n,
            "size_kib": q + (1 if rem else 0),
        }

    def fn_check_rprg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["waypoints"], 1, 10000)
        c = u.int_in(d["cycle_ms"], 1, 10**6)
        cap = u.int_in(d["max_ms"], 1, 10**6)
        hit = u.int_in(d["collisions"], 0, 1000)
        if any(x is None for x in (w, c, cap, hit)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "ms_per_wp": rhe(c, w),
            "slack_ms": cap - c,
            "qualified": (c <= cap) and (hit == 0),
        }

    CHECK_FNS = {
        "netcdf-hdf5-meta-audit": fn_check_ncm,
        "nutrition-label-rounding": fn_check_nut,
        "onet-10882-record-interpret-test-data-parts": fn_check_tdat,
        "onet-10885-identify-required-data-data-acquisition": fn_check_daq,
        "onet-10902-develop-test-program-new-robots": fn_check_rprg,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "cmp_cal": "onet-10903-perform-complex-calculations-part-analysis",
        "phy_dat": "onet-10905-analyze-data-research-conducted-detect",
        "exp_rpt": "onet-10906-report-experimental-results-writing-papers",
        "eis_trn": "onet-16321-analyze-environmental-impact-statements-transport",
        "wat_rpt": "onet-16324-write-technical-reports-publications-water",
    }

    def fn_check_ccal(tid, d, u):
        def rhe(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["vals"]
        mul = u.int_in(d["scale"], 1, 10000)
        if mul is None or type(seq) is not list or len(seq) < 1 or len(seq) > 40:
            return u.inv(tid, "bad_input")
        acc = 0
        for item in seq:
            v = u.int_in(item, -10**6, 10**6)
            if v is None:
                return u.inv(tid, "bad_input")
            acc += v * mul
        return {
            "task_id": tid,
            "status": "valid",
            "cnt": len(seq),
            "scaled_sum": acc,
            "mean_scaled": rhe(acc, len(seq)),
        }

    def fn_check_pdat(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["signal"], 0, 10**8)
        n = u.int_in(d["noise"], 1, 10**8)
        m = u.int_in(d["min_snr_x10"], 1, 10000)
        if any(x is None for x in (s, n, m)):
            return u.inv(tid, "bad_input")
        r = he(s * 10, n)
        return {
            "task_id": tid,
            "status": "valid",
            "snr_x10": r,
            "detected": r >= m,
        }

    def fn_check_erpt(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["trials"], 1, 10000)
        r = u.int_in(d["replicated"], 0, 10000)
        p = u.int_in(d["p_milli"], 0, 1000)
        if any(v is None for v in (t, r, p)) or r > t:
            return u.inv(tid, "bad_input")
        bps = rhe(r * 10000, t)
        s = p <= 50
        return {
            "task_id": tid,
            "status": "valid",
            "rep_bps": bps,
            "sig": s,
            "publishable": s and (bps >= 8000),
        }

    def fn_check_eis(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["noise_db"], 20, 140)
        c = u.int_in(d["cap_db"], 20, 140)
        w = u.int_in(d["wetland_m2"], 0, 10**7)
        if any(x is None for x in (n, c, w)):
            return u.inv(tid, "bad_input")
        over = n - c if n > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "noise_excess_db": over,
            "mitigation_req": (over > 0) or (w > 0),
        }

    def fn_check_wat(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["supply_ml"], 1, 10**9)
        dm = u.int_in(d["demand_ml"], 0, 10**9)
        l = u.int_in(d["loss_bps"], 0, 9000)
        if any(v is None for v in (s, dm, l)):
            return u.inv(tid, "bad_input")
        lost = he(s * l, 10000)
        avail = s - lost
        return {
            "task_id": tid,
            "status": "valid",
            "loss_ml": lost,
            "net_supply_ml": avail,
            "surplus_ml": avail - dm,
            "adequate": avail >= dm,
        }

    CHECK_FNS = {
        "onet-10903-perform-complex-calculations-part-analysis": fn_check_ccal,
        "onet-10905-analyze-data-research-conducted-detect": fn_check_pdat,
        "onet-10906-report-experimental-results-writing-papers": fn_check_erpt,
        "onet-16321-analyze-environmental-impact-statements-transport": fn_check_eis,
        "onet-16324-write-technical-reports-publications-water": fn_check_wat,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Observer lat/lon + target RA/Dec list to night-visibility .ics schedule": "astronomy-obs-window-ics",
  "Cell specs (V/Ah/C-rate) + target V/Wh to valid Series/Parallel pack JSON": "battery-pack-config-calc",
  "Simply-supported/cantilever beam load & section to max bending stress & deflection": "beam-deflection-stress",
  "Unbalanced chemical equation + reactant grams to balanced & limiting-reagent JSON": "chem-stoichiometry-balance",
  "Oligo primer pair sequences (A/T/C/G) to GC%, Tm, length & 3'-clamp audit": "dna-primer-tm-gc-check",
  "Raw GeoJSON FeatureCollection to RFC 7946 winding, bbox & WGS84 audit": "geojson-rfc7946-lint",
  "GPS GPX/KML track XML to distance, elevation gain & pace summary JSON": "gpx-track-elevation-stats",
  "UN ID & shipping name to 49 CFR 172.101 Hazmat Table record": "hazmat-hmt-lookup",
  "ISO 6709 sexagesimal coordinate strings to decimal WGS84 & GeoJSON": "iso6709-coord-convert",
  "Tx dBm, antenna gains, frequency & distance to FSPL & RF fade-margin JSON": "link-budget-rf-calc",
  "Scientific dataset header dump to CF-Convention units & coordinate audit": "netcdf-hdf5-meta-audit",
  "Raw lab nutrient grams to FDA 21 CFR 101.9 Nutrition Facts rounding": "nutrition-label-rounding",
  "Record and interpret test data on parts, assemblies, and mechanisms": "onet-10882-record-interpret-test-data-parts",
  "Identify required data, data acquisition plans, and test parameters": "onet-10885-identify-required-data-data-acquisition",
  "Develop, test, or program new robots": "onet-10902-develop-test-program-new-robots",
  "Perform complex calculations as part of the analysis and evaluation of data, using computers": "onet-10903-perform-complex-calculations-part-analysis",
  "Analyze data from research conducted to detect and measure physical phenomena": "onet-10905-analyze-data-research-conducted-detect",
  "Report experimental results by writing papers for scientific journals or": "onet-10906-report-experimental-results-writing-papers",
  "Analyze environmental impact statements for transportation projects": "onet-16321-analyze-environmental-impact-statements-transport",
  "Write technical reports or publications related to water resources development or water use efficiency": "onet-16324-write-technical-reports-publications-water"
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
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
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
