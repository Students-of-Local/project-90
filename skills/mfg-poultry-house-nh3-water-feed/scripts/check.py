#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-poultry-house-nh3-water-feed."""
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
  "mfg-poultry-house-nh3-water-feed": "mfg-poultry-house-nh3-water-feed",
  "mfg-prescribed-burn-rx-window-qa": "mfg-prescribed-burn-rx-window-qa",
  "mfg-pretreatment-siu-categorical": "mfg-pretreatment-siu-categorical",
  "mfg-public-lands-grazing-aum-bill": "mfg-public-lands-grazing-aum-bill",
  "mfg-r2v3-ewaste-downstream-mass": "mfg-r2v3-ewaste-downstream-mass",
  "mfg-radon-ssd-mitigation-log-qa": "mfg-radon-ssd-mitigation-log-qa",
  "mfg-ras-aquaculture-tan-biofilter": "mfg-ras-aquaculture-tan-biofilter",
  "mfg-reforestation-survival-replant": "mfg-reforestation-survival-replant",
  "mfg-reineke-sdi-stand-thinning": "mfg-reineke-sdi-stand-thinning",
  "mfg-remediation-soil-grid-tonnage": "mfg-remediation-soil-grid-tonnage",
  "mfg-silage-bunker-density-feedout": "mfg-silage-bunker-density-feedout",
  "mfg-snotel-swe-basin-allocation": "mfg-snotel-swe-basin-allocation",
  "mfg-soil-awc-mad-irrig-trigger": "mfg-soil-awc-mad-irrig-trigger",
  "mfg-soil-cec-lime-buffer-ph": "mfg-soil-cec-lime-buffer-ph",
  "mfg-solar-wind-decomm-bond-calc": "mfg-solar-wind-decomm-bond-calc",
  "mfg-title-v-rolling-12mo-pte": "mfg-title-v-rolling-12mo-pte",
  "mfg-tmdl-mixing-zone-mass-bal": "mfg-tmdl-mixing-zone-mass-bal",
  "mfg-trail-ada-grade-culvert-audit": "mfg-trail-ada-grade-culvert-audit",
  "mfg-tsca-pcb-transformer-40cfr761": "mfg-tsca-pcb-transformer-40cfr761",
  "mfg-turf-gdd-mow-paddock-rest": "mfg-turf-gdd-mow-paddock-rest"
}
REQ_FIELDS = {
  "mfg-poultry-house-nh3-water-feed": [
    "init",
    "mort",
    "water_gal",
    "feed_lbs",
    "nh3",
    "avg_wt",
    "tgt_wt"
  ],
  "mfg-prescribed-burn-rx-window-qa": [
    "hours"
  ],
  "mfg-pretreatment-siu-categorical": [
    "facility"
  ],
  "mfg-public-lands-grazing-aum-bill": [
    "head",
    "au_c",
    "days",
    "perm_c",
    "rate_c"
  ],
  "mfg-r2v3-ewaste-downstream-mass": [
    "inbound",
    "lots"
  ],
  "mfg-radon-ssd-mitigation-log-qa": [
    "cfm",
    "vac"
  ],
  "mfg-ras-aquaculture-tan-biofilter": [
    "biomass_kg",
    "feed_kg_day",
    "protein_pct",
    "vtr_x100"
  ],
  "mfg-reforestation-survival-replant": [
    "row_in",
    "within_in",
    "floor_pct",
    "tray_size"
  ],
  "mfg-reineke-sdi-stand-thinning": [
    "tpa",
    "ba_x100",
    "max_sdi",
    "target_pct"
  ],
  "mfg-remediation-soil-grid-tonnage": [
    "area_sqft",
    "clean_in",
    "nonhaz_in",
    "haz_in",
    "density_lb_cy",
    "scale_tons_x10",
    "manifest_tons_x10",
    "tol_pct_x10"
  ],
  "mfg-silage-bunker-density-feedout": [
    "site_id",
    "width_ft",
    "length_ft",
    "height_ft",
    "weight_tons",
    "dm_pct",
    "herd",
    "intake_lb_dm"
  ],
  "mfg-snotel-swe-basin-allocation": [
    "site_id",
    "efficiency_pct",
    "reservoir_af",
    "senior_pct"
  ],
  "mfg-soil-awc-mad-irrig-trigger": [
    "site_id",
    "awc_centi",
    "root_ft",
    "mad_pct",
    "etc_centi",
    "depletion_centi",
    "start_date"
  ],
  "mfg-soil-cec-lime-buffer-ph": [
    "site_id",
    "enp_pct"
  ],
  "mfg-solar-wind-decomm-bond-calc": [
    "site_id",
    "mw",
    "pads",
    "piles",
    "acres",
    "mod_tons",
    "cu_lb",
    "al_lb"
  ],
  "mfg-title-v-rolling-12mo-pte": [
    "units"
  ],
  "mfg-tmdl-mixing-zone-mass-bal": [
    "q_up",
    "c_up",
    "q_eff",
    "c_eff",
    "wqs_cmc",
    "wqs_ccc",
    "wla"
  ],
  "mfg-trail-ada-grade-culvert-audit": [
    "stations"
  ],
  "mfg-tsca-pcb-transformer-40cfr761": [
    "ppm",
    "out_date",
    "manifest_date"
  ],
  "mfg-turf-gdd-mow-paddock-rest": [
    "blocks"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-poultry-house-nh3-water-feed": [
    "avg_wt",
    "feed_lbs",
    "init",
    "mort",
    "nh3",
    "tgt_wt",
    "water_gal"
  ],
  "mfg-prescribed-burn-rx-window-qa": [
    "hours"
  ],
  "mfg-pretreatment-siu-categorical": [
    "facility",
    "lab_csv",
    "samples"
  ],
  "mfg-public-lands-grazing-aum-bill": [
    "au_c",
    "days",
    "head",
    "perm_c",
    "rate_c"
  ],
  "mfg-r2v3-ewaste-downstream-mass": [
    "inbound",
    "lots"
  ],
  "mfg-radon-ssd-mitigation-log-qa": [
    "cfm",
    "log",
    "log_csv",
    "vac"
  ],
  "mfg-ras-aquaculture-tan-biofilter": [
    "biomass_kg",
    "feed_kg_day",
    "protein_pct",
    "vtr_x100"
  ],
  "mfg-reforestation-survival-replant": [
    "floor_pct",
    "plots",
    "plots_csv",
    "row_in",
    "tray_size",
    "within_in"
  ],
  "mfg-reineke-sdi-stand-thinning": [
    "ba_x100",
    "max_sdi",
    "target_pct",
    "tpa"
  ],
  "mfg-remediation-soil-grid-tonnage": [
    "area_sqft",
    "clean_in",
    "density_lb_cy",
    "haz_in",
    "manifest_tons_x10",
    "nonhaz_in",
    "scale_tons_x10",
    "tol_pct_x10"
  ],
  "mfg-silage-bunker-density-feedout": [
    "dm_pct",
    "height_ft",
    "herd",
    "intake_lb_dm",
    "length_ft",
    "site_id",
    "weight_tons",
    "width_ft"
  ],
  "mfg-snotel-swe-basin-allocation": [
    "efficiency_pct",
    "reservoir_af",
    "senior_pct",
    "site_id",
    "stations",
    "swe_csv"
  ],
  "mfg-soil-awc-mad-irrig-trigger": [
    "awc_centi",
    "depletion_centi",
    "etc_centi",
    "mad_pct",
    "root_ft",
    "site_id",
    "start_date"
  ],
  "mfg-soil-cec-lime-buffer-ph": [
    "enp_pct",
    "samples",
    "site_id",
    "soil_csv"
  ],
  "mfg-solar-wind-decomm-bond-calc": [
    "acres",
    "al_lb",
    "cu_lb",
    "mod_tons",
    "mw",
    "pads",
    "piles",
    "site_id"
  ],
  "mfg-title-v-rolling-12mo-pte": [
    "units"
  ],
  "mfg-tmdl-mixing-zone-mass-bal": [
    "c_eff",
    "c_up",
    "q_eff",
    "q_up",
    "wla",
    "wqs_ccc",
    "wqs_cmc"
  ],
  "mfg-trail-ada-grade-culvert-audit": [
    "stations"
  ],
  "mfg-tsca-pcb-transformer-40cfr761": [
    "manifest_date",
    "out_date",
    "ppm"
  ],
  "mfg-turf-gdd-mow-paddock-rest": [
    "blocks"
  ]
}.items()}
CSV_MODES = {
  "mfg-pretreatment-siu-categorical": [
    "samples",
    "lab_csv"
  ],
  "mfg-radon-ssd-mitigation-log-qa": [
    "log",
    "log_csv"
  ],
  "mfg-reforestation-survival-replant": [
    "plots",
    "plots_csv"
  ],
  "mfg-snotel-swe-basin-allocation": [
    "stations",
    "swe_csv"
  ],
  "mfg-soil-cec-lime-buffer-ph": [
    "samples",
    "soil_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_poultry(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        keys = ("init", "mort", "water_gal", "feed_lbs", "nh3", "avg_wt", "tgt_wt")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        a = u.int_in(d["init"], 1, 1000000000)
        b = u.int_in(d["mort"], 0, 1000000000)
        c = u.int_in(d["water_gal"], 0, 1000000000)
        e = u.int_in(d["feed_lbs"], 1, 1000000000)
        f = u.int_in(d["nh3"], 0, 1000000)
        g = u.int_in(d["avg_wt"], 0, 1000000)
        h = u.int_in(d["tgt_wt"], 0, 1000000)
        if a is None or b is None or c is None or e is None or f is None or g is None or h is None:
            return u.inv(tid, "bad_field")
        if b > a:
            return u.inv(tid, "bad_field")
        alive = a - b
        live_bp = u.div_he(alive * 10000, a)
        ratio_c = u.div_he(c * 100, e)
        rf = 160 <= ratio_c <= 200
        nf = f <= 25
        wf = g >= h
        return {"task_id": tid, "status": "valid", "livability_bp": live_bp, "wf_ratio_c": ratio_c, "wf_ok": rf,
                "nh3_ok": nf, "wt_ok": wf, "qa_pass": bool(rf and nf and wf and alive > 0)}

    def fn_check_burn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if "hours" not in d:
            return u.need(tid, ["hours"])
        arr = d["hours"]
        if type(arr) is not list or len(arr) < 1 or len(arr) > 48:
            return u.inv(tid, "bad_field")
        out = []
        for row in arr:
            if type(row) is not dict:
                return u.inv(tid, "bad_field")
            tv = u.int_in(row.get("t"), -100, 140)
            rv = u.int_in(row.get("rh"), 0, 100)
            wv = u.int_in(row.get("w"), 0, 300)
            fv = u.int_in(row.get("f"), 0, 100)
            mv = u.int_in(row.get("m"), 0, 50000)
            if tv is None or rv is None or wv is None or fv is None or mv is None:
                return u.inv(tid, "bad_field")
            within = (40 <= tv <= 95) and (25 <= rv <= 70) and (3 <= wv <= 15) and (8 <= fv <= 20) and (mv >= 1000) and (mv * wv >= 3000)
            if not within:
                out.append("no_go")
            elif wv <= 4 or rv >= 65 or fv <= 9 or mv <= 1200:
                out.append("marginal")
            else:
                out.append("go")
        g = 0
        mg = 0
        for s in out:
            if s == "go":
                g += 1
            elif s == "marginal":
                mg += 1
        ng = len(out) - g - mg
        return {"task_id": tid, "status": "valid", "hours_status": out, "go": g, "marginal": mg,
                "no_go": ng, "plan_ok": (ng == 0 and mg == 0)}

    def fn_check_siu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if "facility" not in d:
            return u.need(tid, ["facility"])
        if u.str_id(d["facility"]) is None:
            return u.inv(tid, "bad_field")
        use_csv = ("lab_csv" in d) and (d["lab_csv"] is not None)
        use_json = ("samples" in d) and (d["samples"] is not None)
        if not use_csv and not use_json:
            return u.need(tid, ["lab_csv", "samples"])
        cnt = 0
        scu = 0
        szn = 0
        mcu = 0
        mzn = 0
        minutes = 0
        out_of_range = False
        if use_csv:
            text = d["lab_csv"]
            if type(text) is not str:
                return u.inv(tid, "bad_field")
            grid = u.parse_csv(text, ("day", "ph_x10", "ph_exc", "cu", "zn"), max_rows=50)
            if grid is None or type(grid) is not list or len(grid) < 1 or len(grid) > 50:
                return u.inv(tid, "bad_field")
            for cells in grid:
                if type(cells) is not list or len(cells) != 5:
                    return u.inv(tid, "bad_field")
                cc = [u.csv_int(cells[0], 1, 400), u.csv_int(cells[1], 0, 140), u.csv_int(cells[2], 0, 1440),
                      u.csv_int(cells[3], 0, 100000), u.csv_int(cells[4], 0, 100000)]
                if any(x is None for x in cc):
                    return u.inv(tid, "bad_field")
                cnt += 1
                scu += cc[3]
                szn += cc[4]
                if cc[3] > mcu:
                    mcu = cc[3]
                if cc[4] > mzn:
                    mzn = cc[4]
                minutes += cc[2]
                if cc[1] < 50 or cc[1] > 125:
                    out_of_range = True
        else:
            arr = d["samples"]
            if type(arr) is not list or len(arr) < 1 or len(arr) > 50:
                return u.inv(tid, "bad_field")
            for s in arr:
                if type(s) is not dict:
                    return u.inv(tid, "bad_field")
                cc = [u.int_in(s.get("day"), 1, 400), u.int_in(s.get("ph_x10"), 0, 140),
                      u.int_in(s.get("ph_exc"), 0, 1440), u.int_in(s.get("cu"), 0, 100000),
                      u.int_in(s.get("zn"), 0, 100000)]
                if any(x is None for x in cc):
                    return u.inv(tid, "bad_field")
                cnt += 1
                scu += cc[3]
                szn += cc[4]
                if cc[3] > mcu:
                    mcu = cc[3]
                if cc[4] > mzn:
                    mzn = cc[4]
                minutes += cc[2]
                if cc[1] < 50 or cc[1] > 125:
                    out_of_range = True
        acu = u.div_he(scu, cnt)
        azn = u.div_he(szn, cnt)
        flag = bool(out_of_range or minutes > 60 or mcu > 207 or mzn > 494 or acu > 171 or azn > 316)
        return {"task_id": tid, "status": "valid", "n": cnt, "max_cu": mcu, "max_zn": mzn,
                "avg_cu": acu, "avg_zn": azn, "exc_min": minutes, "ph_excursion": out_of_range, "snc": flag}

    def fn_check_grazing(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        need = ("head", "au_c", "days", "perm_c", "rate_c")
        absent = [k for k in need if k not in d]
        if absent:
            return u.need(tid, absent)
        h = u.int_in(d["head"], 1, 1000000000)
        af = u.int_in(d["au_c"], 1, 100000)
        dy = u.int_in(d["days"], 1, 36600)
        pc = u.int_in(d["perm_c"], 0, 100000000000)
        rc = u.int_in(d["rate_c"], 0, 1000000)
        if h is None or af is None or dy is None or pc is None or rc is None:
            return u.inv(tid, "bad_field")
        aum_c = u.div_he(h * af * dy * 1000, 30416)
        cents = u.div_he(aum_c * rc, 100)
        exceeds = aum_c > pc
        return {"task_id": tid, "status": "valid", "aum_c": aum_c, "fee_cents": cents, "over_cap": exceeds, "cap_ok": not exceeds}

    def fn_check_r2v3(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("inbound", "lots") if k not in d]
        if missing:
            return u.need(tid, missing)
        mats = ("CRT", "BATTERY", "PCB", "HG_LAMP")
        inbound = d["inbound"]
        if type(inbound) is not dict or len(inbound) == 0:
            return u.inv(tid, "bad_field")
        for k in inbound:
            if type(k) is not str or k not in mats:
                return u.inv(tid, "bad_field")
        base = {}
        for k in mats:
            if k in inbound:
                val = u.int_in(inbound[k], 0, 1000000000)
                if val is None:
                    return u.inv(tid, "bad_field")
                base[k] = val
            else:
                base[k] = 0
        lots = d["lots"]
        if type(lots) is not list or len(lots) < 1 or len(lots) > 200:
            return u.inv(tid, "bad_field")
        agg = {k: 0 for k in mats}
        cert_all = True
        for lot in lots:
            if type(lot) is not dict:
                return u.inv(tid, "bad_field")
            mat = lot.get("mat")
            if type(mat) is not str or mat not in mats:
                return u.inv(tid, "bad_field")
            lbs = u.int_in(lot.get("lbs"), 0, 1000000000)
            if lbs is None:
                return u.inv(tid, "bad_field")
            cert = lot.get("certified")
            if type(cert) is not bool:
                return u.inv(tid, "bad_field")
            agg[mat] += lbs
            if cert is False:
                cert_all = False
        ok = cert_all
        for k in mats:
            if agg[k] != base[k]:
                ok = False
        return {"task_id": tid, "status": "valid", "totals": {k: agg[k] for k in mats},
                "total_inbound": sum(base.values()), "total_lots": sum(agg.values()),
                "all_certified": cert_all, "bijection_ok": bool(ok)}

    CHECK_FNS = {
        "mfg-poultry-house-nh3-water-feed": fn_check_poultry,
        "mfg-prescribed-burn-rx-window-qa": fn_check_burn,
        "mfg-pretreatment-siu-categorical": fn_check_siu,
        "mfg-public-lands-grazing-aum-bill": fn_check_grazing,
        "mfg-r2v3-ewaste-downstream-mass": fn_check_r2v3,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_radon(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        absent = [k for k in ("cfm", "vac") if d.get(k) is None]
        use_j = d.get("log") is not None
        use_c = d.get("log_csv") is not None
        if not use_j and not use_c: absent += ["log", "log_csv"]
        if absent: return u.need(tid, absent)
        fan = u.int_in(d["cfm"], 10, 100000)
        vac = u.int_in(d["vac"], 1, 100000)
        if fan is None or vac is None: return u.inv(tid, "invalid_input")
        arr = []
        if use_j:
            src = d["log"]
            if not isinstance(src, list) or len(src) < 60 or len(src) > 5000: return u.inv(tid, "invalid_input")
            for x in src:
                if isinstance(x, bool) or not isinstance(x, int) or x < 0 or x > 9999: return u.inv(tid, "invalid_input")
                arr.append(x)
        else:
            src = d["log_csv"]
            if not isinstance(src, str): return u.inv(tid, "invalid_input")
            prs = u.parse_csv(src, ("p",), max_rows=5000)
            if prs is None or len(prs) < 60: return u.inv(tid, "invalid_input")
            for rec in prs:
                if not isinstance(rec, list) or len(rec) != 1: return u.inv(tid, "invalid_input")
                num = u.csv_int(rec[0], 0, 9999)
                if num is None: return u.inv(tid, "invalid_input")
                arr.append(num)
        avg = u.div_he(sum(arr[12:60]) * 100, 48)
        return {"task_id": tid, "status": "valid", "mean_pci_x100": avg, "under4": avg < 400, "under2": avg < 200, "fan_cfm": fan, "vac_pa": vac}

    def fn_check_ras(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        missing = [k for k in ("biomass_kg", "feed_kg_day", "protein_pct", "vtr_x100") if d.get(k) is None]
        if missing: return u.need(tid, missing)
        biomass = u.int_in(d["biomass_kg"], 1, 1000000000)
        feed = u.int_in(d["feed_kg_day"], 1, 1000000000)
        protein = u.int_in(d["protein_pct"], 1, 100)
        vtr = u.int_in(d["vtr_x100"], 1, 100000)
        if biomass is None or feed is None or protein is None or vtr is None: return u.inv(tid, "invalid_input")
        tan = feed * protein * 92
        media = u.div_he(tan * 100, vtr)
        o2 = feed * 40 + biomass
        return {"task_id": tid, "status": "valid", "tan_g_day_x100": tan, "media_m2_x100": media, "lox_o2_kg_day_x100": o2}

    def fn_check_reforest(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        absent = [k for k in ("row_in", "within_in", "floor_pct", "tray_size") if d.get(k) is None]
        use_j = d.get("plots") is not None
        use_c = d.get("plots_csv") is not None
        if not use_j and not use_c: absent += ["plots", "plots_csv"]
        if absent: return u.need(tid, absent)
        rs = u.int_in(d["row_in"], 1, 1000)
        ts = u.int_in(d["within_in"], 1, 1000)
        fl = u.int_in(d["floor_pct"], 1, 100)
        tr = u.int_in(d["tray_size"], 1, 10000)
        if rs is None or ts is None or fl is None or tr is None: return u.inv(tid, "invalid_input")
        sl = 0
        st = 0
        if use_j:
            grp = d["plots"]
            if not isinstance(grp, list) or len(grp) < 1 or len(grp) > 50: return u.inv(tid, "invalid_input")
            for ent in grp:
                if not isinstance(ent, dict): return u.inv(tid, "invalid_input")
                lv = u.int_in(ent.get("l"), 0, 1000000000)
                tt = u.int_in(ent.get("t"), 0, 1000000000)
                if lv is None or tt is None or tt <= 0 or lv > tt: return u.inv(tid, "invalid_input")
                sl += lv
                st += tt
        else:
            src = d["plots_csv"]
            if not isinstance(src, str): return u.inv(tid, "invalid_input")
            prs = u.parse_csv(src, ("l", "t"), max_rows=50)
            if prs is None or len(prs) < 1: return u.inv(tid, "invalid_input")
            for rec in prs:
                if not isinstance(rec, list) or len(rec) != 2: return u.inv(tid, "invalid_input")
                lv = u.csv_int(rec[0], 0, 1000000000)
                tt = u.csv_int(rec[1], 0, 1000000000)
                if lv is None or tt is None or tt <= 0 or lv > tt: return u.inv(tid, "invalid_input")
                sl += lv
                st += tt
        if st <= 0: return u.inv(tid, "invalid_input")
        tpa = u.div_he(43560 * 144, rs * ts)
        surv = u.div_he(sl * 10000, st)
        live_tpa = u.div_he(tpa * sl * 100, st)
        target = tpa * fl
        deficit = target - live_tpa
        if deficit < 0: deficit = 0
        trays = (deficit + 100 * tr - 1) // (100 * tr) if deficit > 0 else 0
        return {"task_id": tid, "status": "valid", "trees_per_acre": tpa, "survival_pct_x100": surv, "live_tpa_x100": live_tpa, "target_tpa_x100": target, "replant_trays": trays, "meets_floor": live_tpa >= target}

    def fn_check_reineke(tid, d, u):
        import math
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        absent = [k for k in ("tpa", "ba_x100", "max_sdi", "target_pct") if d.get(k) is None]
        if absent: return u.need(tid, absent)
        count = u.int_in(d["tpa"], 1, 100000)
        basal = u.int_in(d["ba_x100"], 1, 1000000000000)
        limsdi = u.int_in(d["max_sdi"], 100, 1000)
        thin = u.int_in(d["target_pct"], 1, 100)
        if count is None or basal is None or limsdi is None or thin is None: return u.inv(tid, "invalid_input")
        dq = math.isqrt(u.div_he(basal * 100000000, 5454 * count))
        if dq <= 0: return u.inv(tid, "invalid_input")
        bound = (10 ** 237) * pow(dq, 321)
        lo = 0
        hi = 1
        while pow(hi, 200) <= bound: hi *= 2
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if pow(mid, 200) <= bound: lo = mid
            else: hi = mid
        f = lo
        if f <= 0: return u.inv(tid, "invalid_input")
        sdi = u.div_he(count * f, 10000)
        mp = u.div_he(sdi * 100, limsdi)
        target_tpa = u.div_he(limsdi * thin * 10000, f)
        cut = count - target_tpa
        if cut < 0: cut = 0
        return {"task_id": tid, "status": "valid", "dq_in_x100": dq, "sdi_x100": sdi, "max_sdi_pct_x100": mp, "target_tpa": target_tpa, "trees_to_cut": cut}

    def fn_check_remed(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        keys = ("area_sqft", "clean_in", "nonhaz_in", "haz_in", "density_lb_cy", "scale_tons_x10", "manifest_tons_x10", "tol_pct_x10")
        absent = [k for k in keys if d.get(k) is None]
        if absent: return u.need(tid, absent)
        area = u.int_in(d["area_sqft"], 1, 1000000000)
        clean = u.int_in(d["clean_in"], 0, 10000)
        non = u.int_in(d["nonhaz_in"], 0, 10000)
        haz = u.int_in(d["haz_in"], 0, 10000)
        dens = u.int_in(d["density_lb_cy"], 1, 100000)
        scale = u.int_in(d["scale_tons_x10"], 0, 1000000000000)
        man = u.int_in(d["manifest_tons_x10"], 0, 1000000000000)
        tol = u.int_in(d["tol_pct_x10"], 0, 10000)
        if area is None or clean is None or non is None or haz is None or dens is None or scale is None or man is None or tol is None: return u.inv(tid, "invalid_input")
        if clean + non + haz <= 0: return u.inv(tid, "invalid_input")
        cc = u.div_he(area * clean * 100, 324)
        nc = u.div_he(area * non * 100, 324)
        hc = u.div_he(area * haz * 100, 324)
        tc = cc + nc + hc
        ct = u.div_he(cc * dens, 20000)
        nt = u.div_he(nc * dens, 20000)
        ht = u.div_he(hc * dens, 20000)
        comp = ct + nt + ht
        margin = u.div_he(scale * tol, 1000)
        ok = abs(comp - scale) <= margin and abs(comp - man) <= margin
        return {"task_id": tid, "status": "valid", "clean_cy_x100": cc, "nonhaz_cy_x100": nc, "haz_cy_x100": hc, "total_cy_x100": tc, "clean_tons_x10": ct, "nonhaz_tons_x10": nt, "haz_tons_x10": ht, "computed_tons_x10": comp, "tieout": ok}

    CHECK_FNS = {
        "mfg-radon-ssd-mitigation-log-qa": fn_check_radon,
        "mfg-ras-aquaculture-tan-biofilter": fn_check_ras,
        "mfg-reforestation-survival-replant": fn_check_reforest,
        "mfg-reineke-sdi-stand-thinning": fn_check_reineke,
        "mfg-remediation-soil-grid-tonnage": fn_check_remed,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_silage(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("site_id", "width_ft", "length_ft", "height_ft", "weight_tons", "dm_pct", "herd", "intake_lb_dm")
        miss = [k for k in fields if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        limits = (
            ("width_ft", 1, 500), ("length_ft", 1, 2000), ("height_ft", 1, 100),
            ("weight_tons", 1, 100000), ("dm_pct", 1, 100), ("herd", 1, 100000), ("intake_lb_dm", 1, 200),
        )
        nums = [u.int_in(d[k], lo, hi) for k, lo, hi in limits]
        if any(v is None for v in nums):
            return u.inv(tid, "bad_input")
        w, ln, h, tons, dm, herd, intake = nums
        bunker_cuft = w * ln * h
        total_lb = tons * 2000
        dm_lb_x100 = total_lb * dm
        as_fed = u.div_he(total_lb, bunker_cuft)
        dm_den = u.div_he(dm_lb_x100, bunker_cuft * 100)
        daily_dm = herd * intake
        feed_days = u.div_he(dm_lb_x100, daily_dm * 100)
        # Daily face advance in inches = (daily_dm / (dm_density * w * h)) * 12 = daily_dm * 1200 * ln / (dm * total_lb)
        face_in = u.div_he(daily_dm * 1200 * ln, dm * total_lb)
        return {
            "task_id": tid,
            "status": "valid",
            "as_fed_density_lb_cuft": as_fed,
            "dm_density_lb_cuft": dm_den,
            "face_inches_day": face_in,
            "days": feed_days,
            "density_ok": dm_den >= 15,
            "face_ok": face_in >= 6,
        }

    def fn_check_swe(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in ("site_id", "efficiency_pct", "reservoir_af", "senior_pct") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        eff = u.int_in(d["efficiency_pct"], 0, 100)
        res_af = u.int_in(d["reservoir_af"], 0, 10**8)
        sen_pct = u.int_in(d["senior_pct"], 0, 100)
        if None in (eff, res_af, sen_pct):
            return u.inv(tid, "bad_input")
        records = []
        if d.get("swe_csv") is not None:
            if type(d["swe_csv"]) is not str:
                return u.inv(tid, "bad_input")
            tbl = u.parse_csv(d["swe_csv"], ("elev_ft", "swe_in", "normal_in", "acres"), max_rows=50)
            if not tbl:
                return u.inv(tid, "bad_input")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) < 4:
                    return u.inv(tid, "bad_input")
                vals = (
                    u.csv_int(row[0], 0, 20000),
                    u.csv_int(row[1], 0, 1000),
                    u.csv_int(row[2], 1, 1000),
                    u.csv_int(row[3], 1, 10**7),
                )
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                records.append(vals)
        elif d.get("stations") is not None:
            raw = d["stations"]
            if type(raw) is not list or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_input")
            for row in raw:
                if type(row) is not dict:
                    return u.inv(tid, "bad_input")
                vals = (
                    u.int_in(row.get("elev_ft"), 0, 20000),
                    u.int_in(row.get("swe_in"), 0, 1000),
                    u.int_in(row.get("normal_in"), 1, 1000),
                    u.int_in(row.get("acres"), 1, 10**7),
                )
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                records.append(vals)
        else:
            return u.need(tid, ["swe_csv"])
        w_swe = sum(s * a for _, s, _, a in records)
        w_norm = sum(n * a for _, _, n, a in records)
        if w_norm <= 0:
            return u.inv(tid, "bad_input")
        pct_norm = u.div_he(w_swe * 100, w_norm)
        forecast = u.div_he(w_swe * eff, 1200)
        usable = min(res_af, forecast)
        senior = u.div_he(usable * sen_pct, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "station_count": len(records),
            "swe_pct_normal": pct_norm,
            "forecast_af": forecast,
            "available_af": usable,
            "senior_af": senior,
            "junior_af": usable - senior,
        }

    def fn_check_awc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("site_id", "awc_centi", "root_ft", "mad_pct", "etc_centi", "depletion_centi", "start_date")
        miss = [k for k in fields if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        awc = u.int_in(d["awc_centi"], 1, 1000)
        root = u.int_in(d["root_ft"], 1, 20)
        mad = u.int_in(d["mad_pct"], 1, 100)
        etc = u.int_in(d["etc_centi"], 1, 1000)
        depl = u.int_in(d["depletion_centi"], 0, 100000)
        start_dt = u.parse_date(d["start_date"])
        if None in (awc, root, mad, etc, depl, start_dt):
            return u.inv(tid, "bad_input")
        raw_cap = u.div_he(awc * root * mad, 100)
        in_deficit = depl >= raw_cap
        trig_days = 0 if in_deficit else -(-(raw_cap - depl) // etc)
        return {
            "task_id": tid,
            "status": "valid",
            "raw_centi": raw_cap,
            "trigger_days": trig_days,
            "trigger_date_ordinal": start_dt.toordinal() + trig_days,
            "deficit": in_deficit,
        }

    def fn_check_lime(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in ("site_id", "enp_pct") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        enp = u.int_in(d["enp_pct"], 1, 100)
        if enp is None:
            return u.inv(tid, "bad_input")
        cols = ("buffer_ph_x10", "cec_tenths", "ca_tenths", "mg_tenths", "k_tenths")
        samples = []
        if d.get("soil_csv") is not None:
            if type(d["soil_csv"]) is not str:
                return u.inv(tid, "bad_input")
            tbl = u.parse_csv(d["soil_csv"], cols, max_rows=50)
            if not tbl:
                return u.inv(tid, "bad_input")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) < 5:
                    return u.inv(tid, "bad_input")
                vals = (
                    u.csv_int(row[0], 30, 80),
                    u.csv_int(row[1], 1, 1000),
                    u.csv_int(row[2], 0, 2000),
                    u.csv_int(row[3], 0, 1000),
                    u.csv_int(row[4], 0, 1000),
                )
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                samples.append(vals)
        elif d.get("samples") is not None:
            raw = d["samples"]
            if type(raw) is not list or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_input")
            for row in raw:
                if type(row) is not dict:
                    return u.inv(tid, "bad_input")
                vals = (
                    u.int_in(row.get("buffer_ph_x10"), 30, 80),
                    u.int_in(row.get("cec_tenths"), 1, 1000),
                    u.int_in(row.get("ca_tenths"), 0, 2000),
                    u.int_in(row.get("mg_tenths"), 0, 1000),
                    u.int_in(row.get("k_tenths"), 0, 1000),
                )
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                samples.append(vals)
        else:
            return u.need(tid, ["soil_csv"])
        base_sum = sum(ca + mg + k for _, _, ca, mg, k in samples)
        cec_sum = sum(cec for _, cec, _, _, _ in samples)
        if cec_sum <= 0:
            return u.inv(tid, "bad_input")
        raw_lime = sum(max(0, 68 - bp) * 2 for bp, _, _, _, _ in samples)
        return {
            "task_id": tid,
            "status": "valid",
            "sample_count": len(samples),
            "bs_pct": u.div_he(base_sum * 100, cec_sum),
            "lime_hundredths_ton_ac": u.div_he(raw_lime * 10, len(samples)),
            "product_hundredths_ton_ac": u.div_he(raw_lime * 1000, len(samples) * enp),
        }

    def fn_check_decomm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("site_id", "mw", "pads", "piles", "acres", "mod_tons", "cu_lb", "al_lb")
        miss = [k for k in fields if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        bounds = (
            ("mw", 1, 2000), ("pads", 0, 100000), ("piles", 0, 1000000),
            ("acres", 0, 1000000), ("mod_tons", 0, 1000000), ("cu_lb", 0, 10**9), ("al_lb", 0, 10**9),
        )
        nums = [u.int_in(d[k], lo, hi) for k, lo, hi in bounds]
        if any(v is None for v in nums):
            return u.inv(tid, "bad_input")
        mw, pads, piles, acres, mods, cu, al = nums
        c_demo = 120000 * mw + 450 * piles + 900 * pads
        c_crush = 1200 * pads
        c_recyc = 300 * mods
        c_recl = 8000 * acres
        c_salv = 2 * cu + al + 40 * piles
        return {
            "task_id": tid,
            "status": "valid",
            "demo_cost": c_demo,
            "crush_cost": c_crush,
            "recycle_cost": c_recyc,
            "reclaim_cost": c_recl,
            "salvage_credit": c_salv,
            "bond_est": (c_demo + c_crush + c_recyc + c_recl) - c_salv,
        }

    CHECK_FNS = {
        "mfg-silage-bunker-density-feedout": fn_check_silage,
        "mfg-snotel-swe-basin-allocation": fn_check_swe,
        "mfg-soil-awc-mad-irrig-trigger": fn_check_awc,
        "mfg-soil-cec-lime-buffer-ph": fn_check_lime,
        "mfg-solar-wind-decomm-bond-calc": fn_check_decomm,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_pte(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if any(k != "units" for k in d):
            return u.inv(tid, "unknown_field")
        if "units" not in d:
            return u.need(tid, ["units"])
        raw_units = d["units"]
        if type(raw_units) is not list or not (1 <= len(raw_units) <= 50):
            return u.inv(tid, "bad_units")
        req_cols = frozenset(("id", "nox", "voc", "pm", "hap", "cap"))
        pollutants = ("nox", "voc", "pm", "hap")
        parsed = []
        for rec in raw_units:
            if type(rec) is not dict or set(rec) != req_cols:
                return u.inv(tid, "bad_unit")
            uid = u.str_id(rec["id"])
            if uid is None:
                return u.inv(tid, "bad_unit")
            p_vals = [u.int_in(rec[k], 0, 10**9) for k in pollutants]
            cap = u.int_in(rec["cap"], 0, 10**9)
            if cap is None or any(v is None for v in p_vals):
                return u.inv(tid, "bad_unit")
            if cap < 1:
                return u.inv(tid, "bad_cap")
            parsed.append((uid, p_vals, cap))
        pol_totals = {k: sum(p[i] for _, p, _ in parsed) for i, k in enumerate(pollutants)}
        unit_rows = []
        alert_ids = []
        for uid, p_vals, cap in parsed:
            u_sum = sum(p_vals)
            flag = u_sum * 5 > cap * 4
            if flag:
                alert_ids.append(uid)
            unit_rows.append({"id": uid, "total": u_sum, "cap": cap, "alert": flag})
        return {
            "task_id": tid,
            "status": "valid",
            "totals": pol_totals,
            "total": sum(pol_totals.values()),
            "units": unit_rows,
            "alerts": alert_ids,
        }

    def fn_check_tmdl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req_keys = ("q_up", "c_up", "q_eff", "c_eff", "wqs_cmc", "wqs_ccc", "wla")
        if not set(d).issubset(req_keys):
            return u.inv(tid, "unknown_field")
        miss = sorted(k for k in req_keys if k not in d)
        if miss:
            return u.need(tid, miss)
        q_up = u.int_in(d["q_up"], 1, 10**9)
        c_up = u.int_in(d["c_up"], 0, 10**9)
        q_eff = u.int_in(d["q_eff"], 1, 10**9)
        c_eff = u.int_in(d["c_eff"], 0, 10**9)
        wmc = u.int_in(d["wqs_cmc"], 0, 10**9)
        wcc = u.int_in(d["wqs_ccc"], 0, 10**9)
        wla = u.int_in(d["wla"], 0, 10**9)
        if None in (q_up, c_up, q_eff, c_eff, wmc, wcc, wla):
            return u.inv(tid, "bad_number")
        mass_num = q_up * c_up + q_eff * c_eff
        flow_den = q_up + q_eff
        ok_cmc = mass_num <= wmc * flow_den
        ok_ccc = mass_num <= wcc * flow_den
        ok_wla = mass_num <= wla * flow_den
        return {
            "task_id": tid,
            "status": "valid",
            "mix_num": mass_num,
            "mix_den": flow_den,
            "mix": u.div_he(mass_num, flow_den),
            "acute_ok": ok_cmc,
            "chronic_ok": ok_ccc,
            "wla_ok": ok_wla,
            "compliant": ok_cmc and ok_ccc and ok_wla,
        }

    def fn_check_trail(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if any(k != "stations" for k in d):
            return u.inv(tid, "unknown_field")
        if "stations" not in d:
            return u.need(tid, ["stations"])
        raw_st = d["stations"]
        if type(raw_st) is not list or not (1 <= len(raw_st) <= 50):
            return u.inv(tid, "bad_stations")
        st_cols = frozenset(("seg_ft", "run_bp", "cross_bp", "tread_in", "span_ft", "load_lb", "rated_lb"))
        results = []
        for idx, rec in enumerate(raw_st):
            if type(rec) is not dict or set(rec) != st_cols:
                return u.inv(tid, "bad_station")
            seg = u.int_in(rec["seg_ft"], 1, 100000)
            run = u.int_in(rec["run_bp"], 0, 100000)
            cross = u.int_in(rec["cross_bp"], 0, 100000)
            tread = u.int_in(rec["tread_in"], 0, 10000)
            span = u.int_in(rec["span_ft"], 0, 100000)
            load = u.int_in(rec["load_lb"], 0, 10**9)
            rated = u.int_in(rec["rated_lb"], 0, 10**9)
            if None in (seg, run, cross, tread, span, load, rated):
                return u.inv(tid, "bad_station")
            ok_grade = (run <= 500) or (run <= 833 and seg <= 30)
            bad_cross = cross >= 500
            ok_tread = tread >= 36
            ok_load = (span == 0) or (load <= rated)
            row_ok = ok_grade and ok_tread and ok_load and (not bad_cross)
            results.append({
                "idx": idx,
                "grade_ok": ok_grade,
                "cross_flag": bad_cross,
                "tread_ok": ok_tread,
                "load_ok": ok_load,
                "ok": row_ok,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "stations": results,
            "all_ok": all(r["ok"] for r in results),
            "flags": sum(1 for r in results if r["cross_flag"]),
        }

    def fn_check_pcb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req_keys = ("ppm", "out_date", "manifest_date")
        if not set(d).issubset(req_keys):
            return u.inv(tid, "unknown_field")
        miss = sorted(k for k in req_keys if k not in d)
        if miss:
            return u.need(tid, miss)
        ppm = u.int_in(d["ppm"], 0, 1000000)
        if ppm is None:
            return u.inv(tid, "bad_ppm")
        out_dt = u.parse_date(d["out_date"])
        man_dt = u.parse_date(d["manifest_date"])
        if out_dt is None or man_dt is None:
            return u.inv(tid, "bad_date")
        if man_dt < out_dt:
            return u.inv(tid, "date_order")
        category = "non_pcb" if ppm < 50 else ("pcb_contaminated" if ppm < 500 else "pcb_equipment")
        elapsed = (man_dt - out_dt).days
        ok_1yr = elapsed <= 365
        return {
            "task_id": tid,
            "status": "valid",
            "ppm": ppm,
            "class": category,
            "days_stored": elapsed,
            "within_1yr": ok_1yr,
            "disposal_ok": ok_1yr,
        }

    def fn_check_turf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if any(k != "blocks" for k in d):
            return u.inv(tid, "unknown_field")
        if "blocks" not in d:
            return u.need(tid, ["blocks"])
        raw_blk = d["blocks"]
        if type(raw_blk) is not list or not (1 <= len(raw_blk) <= 50):
            return u.inv(tid, "bad_blocks")
        blk_cols = frozenset(("pre", "post", "rest", "season"))
        min_rest = {"spring": 14, "summer": 21, "fall": 28, "winter": 45}
        rows = []
        for idx, rec in enumerate(raw_blk):
            if type(rec) is not dict or set(rec) != blk_cols:
                return u.inv(tid, "bad_block")
            pre = u.int_in(rec["pre"], 1, 100000)
            post = u.int_in(rec["post"], 0, 100000)
            rest = u.int_in(rec["rest"], 0, 100000)
            if None in (pre, post, rest):
                return u.inv(tid, "bad_block")
            season = rec["season"]
            if type(season) is not str or season not in min_rest:
                return u.inv(tid, "bad_season")
            ok_rule = post * 3 >= pre * 2
            ok_rest = rest >= min_rest[season]
            rows.append({"idx": idx, "rule_ok": ok_rule, "rest_ok": ok_rest, "ok": ok_rule and ok_rest})
        return {"task_id": tid, "status": "valid", "blocks": rows, "all_ok": all(r["ok"] for r in rows)}

    CHECK_FNS = {
        "mfg-title-v-rolling-12mo-pte": fn_check_pte,
        "mfg-tmdl-mixing-zone-mass-bal": fn_check_tmdl,
        "mfg-trail-ada-grade-culvert-audit": fn_check_trail,
        "mfg-tsca-pcb-transformer-40cfr761": fn_check_pcb,
        "mfg-turf-gdd-mow-paddock-rest": fn_check_turf,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Broiler house daily mortality, water gal, feed lbs & NH3 ppm to flock QA": "mfg-poultry-house-nh3-water-feed",
  "Hourly fire-weather forecast (T, RH, wind, 10h fuel, mixing ht) to Rx burn QA": "mfg-prescribed-burn-rx-window-qa",
  "Industrial user effluent heavy-metal/pH/FOG lab CSV to 40 CFR 403/433 limit": "mfg-pretreatment-siu-categorical",
  "USFS/BLM grazing allotment turnout/gather counts & AUM rate to lease tie-out": "mfg-public-lands-grazing-aum-bill",
  "E-waste R2v3/e-Stewards inbound disassembly & smelter settlement to mass tie": "mfg-r2v3-ewaste-downstream-mass",
  "Radon SSD sub-slab vacuum, fan CFM & post-mitigation CRM hourly CSV to <4 pCi": "mfg-radon-ssd-mitigation-log-qa",
  "Recirculating aquaculture biomass & feed kg/day to TAN, biofilter m2 & O2": "mfg-ras-aquaculture-tan-biofilter",
  "Planted stand seedling row-spacing & Year-1/3 plot survival CSV to replant QA": "mfg-reforestation-survival-replant",
  "Forest stand TPA & quadratic mean diameter Dq to Reineke SDI & thin target": "mfg-reineke-sdi-stand-thinning",
  "Remediation excavation grid polygons, depth lifts & soil density to haul manifest": "mfg-remediation-soil-grid-tonnage",
  "Bunker/drive-over pile dims, forage DM% & herd intake to density & face rate": "mfg-silage-bunker-density-feedout",
  "Watershed SNOTEL SWE % normal CSV + reservoir storage to irrigation allotment": "mfg-snotel-swe-basin-allocation",
  "Soil layer AWC in/ft, root depth, MAD % & daily ETc to irrigation trigger date": "mfg-soil-awc-mad-irrig-trigger",
  "Lab soil-test CSV (pH, buffer pH, CEC, Ca/Mg/K) to CCE-adjusted lime tons/ac": "mfg-soil-cec-lime-buffer-ph",
  "Utility solar/wind site MW, concrete pads, steel piles & Cu cable to bond est": "mfg-solar-wind-decomm-bond-calc",
  "Monthly stack/fuel/solvent logs to rolling 12-month NOx, VOC, PM & HAP PTE": "mfg-title-v-rolling-12mo-pte",
  "Upstream river 7Q10 flow/conc + outfall effluent to TMDL mixing-zone conc": "mfg-tmdl-mixing-zone-mass-bal",
  "Recreation trail station grades, tread width & boardwalk spans to FS/ADA QA": "mfg-trail-ada-grade-culvert-audit",
  "Electrical substation transformer oil PCB ppm logs to TSCA 40 CFR 761 audit": "mfg-tsca-pcb-transformer-40cfr761",
  "Turf/forage height measurements, growth rate & weather to mowing/rest schedule": "mfg-turf-gdd-mow-paddock-rest"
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
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
