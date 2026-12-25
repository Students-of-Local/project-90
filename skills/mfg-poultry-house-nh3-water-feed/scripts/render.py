#!/usr/bin/env python3
"""Deterministic renderer for mfg-poultry-house-nh3-water-feed."""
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
    def fn_render_poultry(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        req = ("init", "mort", "water_gal", "feed_lbs", "nh3", "avg_wt", "tgt_wt")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        init = u.int_in(d["init"], 1, 1000000000)
        mort = u.int_in(d["mort"], 0, 1000000000)
        water = u.int_in(d["water_gal"], 0, 1000000000)
        feed = u.int_in(d["feed_lbs"], 1, 1000000000)
        nh3 = u.int_in(d["nh3"], 0, 1000000)
        avg = u.int_in(d["avg_wt"], 0, 1000000)
        tgt = u.int_in(d["tgt_wt"], 0, 1000000)
        if init is None or mort is None or water is None or feed is None or nh3 is None or avg is None or tgt is None:
            return u.inv(tid, "bad_field")
        if mort > init:
            return u.inv(tid, "bad_field")
        live = init - mort
        liv = u.div_he(live * 10000, init)
        wf = u.div_he(water * 100, feed)
        wf_ok = 160 <= wf <= 200
        nh3_ok = nh3 <= 25
        wt_ok = avg >= tgt
        return {"task_id": tid, "status": "valid", "livability_bp": liv, "wf_ratio_c": wf, "wf_ok": wf_ok,
                "nh3_ok": nh3_ok, "wt_ok": wt_ok, "qa_pass": bool(wf_ok and nh3_ok and wt_ok and live > 0)}

    def fn_render_burn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if "hours" not in d:
            return u.need(tid, ["hours"])
        hours = d["hours"]
        if type(hours) is not list or len(hours) < 1 or len(hours) > 48:
            return u.inv(tid, "bad_field")
        sts = []
        for h in hours:
            if type(h) is not dict:
                return u.inv(tid, "bad_field")
            t = u.int_in(h.get("t"), -100, 140)
            rh = u.int_in(h.get("rh"), 0, 100)
            w = u.int_in(h.get("w"), 0, 300)
            f = u.int_in(h.get("f"), 0, 100)
            m = u.int_in(h.get("m"), 0, 50000)
            if t is None or rh is None or w is None or f is None or m is None:
                return u.inv(tid, "bad_field")
            ok = (40 <= t <= 95) and (25 <= rh <= 70) and (3 <= w <= 15) and (8 <= f <= 20) and (m >= 1000) and (m * w >= 3000)
            if not ok:
                sts.append("no_go")
            elif w <= 4 or rh >= 65 or f <= 9 or m <= 1200:
                sts.append("marginal")
            else:
                sts.append("go")
        go = sum(1 for s in sts if s == "go")
        mar = sum(1 for s in sts if s == "marginal")
        ng = len(sts) - go - mar
        return {"task_id": tid, "status": "valid", "hours_status": sts, "go": go, "marginal": mar,
                "no_go": ng, "plan_ok": (ng == 0 and mar == 0)}

    def fn_render_siu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if "facility" not in d:
            return u.need(tid, ["facility"])
        if u.str_id(d["facility"]) is None:
            return u.inv(tid, "bad_field")
        has_csv = ("lab_csv" in d) and (d["lab_csv"] is not None)
        has_json = ("samples" in d) and (d["samples"] is not None)
        if not has_csv and not has_json:
            return u.need(tid, ["lab_csv", "samples"])
        n = 0
        sum_cu = 0
        sum_zn = 0
        max_cu = 0
        max_zn = 0
        exc = 0
        ph_bad = False
        if has_csv:
            raw = d["lab_csv"]
            if type(raw) is not str:
                return u.inv(tid, "bad_field")
            rows = u.parse_csv(raw, ("day", "ph_x10", "ph_exc", "cu", "zn"), max_rows=50)
            if rows is None or type(rows) is not list or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_field")
            for row in rows:
                if type(row) is not list or len(row) != 5:
                    return u.inv(tid, "bad_field")
                dv = u.csv_int(row[0], 1, 400)
                ph = u.csv_int(row[1], 0, 140)
                pe = u.csv_int(row[2], 0, 1440)
                cu = u.csv_int(row[3], 0, 100000)
                zn = u.csv_int(row[4], 0, 100000)
                if dv is None or ph is None or pe is None or cu is None or zn is None:
                    return u.inv(tid, "bad_field")
                n += 1
                sum_cu += cu
                sum_zn += zn
                if cu > max_cu:
                    max_cu = cu
                if zn > max_zn:
                    max_zn = zn
                exc += pe
                if ph < 50 or ph > 125:
                    ph_bad = True
        else:
            samples = d["samples"]
            if type(samples) is not list or len(samples) < 1 or len(samples) > 50:
                return u.inv(tid, "bad_field")
            for s in samples:
                if type(s) is not dict:
                    return u.inv(tid, "bad_field")
                dv = u.int_in(s.get("day"), 1, 400)
                ph = u.int_in(s.get("ph_x10"), 0, 140)
                pe = u.int_in(s.get("ph_exc"), 0, 1440)
                cu = u.int_in(s.get("cu"), 0, 100000)
                zn = u.int_in(s.get("zn"), 0, 100000)
                if dv is None or ph is None or pe is None or cu is None or zn is None:
                    return u.inv(tid, "bad_field")
                n += 1
                sum_cu += cu
                sum_zn += zn
                if cu > max_cu:
                    max_cu = cu
                if zn > max_zn:
                    max_zn = zn
                exc += pe
                if ph < 50 or ph > 125:
                    ph_bad = True
        avg_cu = u.div_he(sum_cu, n)
        avg_zn = u.div_he(sum_zn, n)
        snc = bool(ph_bad or exc > 60 or max_cu > 207 or max_zn > 494 or avg_cu > 171 or avg_zn > 316)
        return {"task_id": tid, "status": "valid", "n": n, "max_cu": max_cu, "max_zn": max_zn,
                "avg_cu": avg_cu, "avg_zn": avg_zn, "exc_min": exc, "ph_excursion": ph_bad, "snc": snc}

    def fn_render_grazing(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        req = ("head", "au_c", "days", "perm_c", "rate_c")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        head = u.int_in(d["head"], 1, 1000000000)
        au = u.int_in(d["au_c"], 1, 100000)
        days = u.int_in(d["days"], 1, 36600)
        perm = u.int_in(d["perm_c"], 0, 100000000000)
        rate = u.int_in(d["rate_c"], 0, 1000000)
        if head is None or au is None or days is None or perm is None or rate is None:
            return u.inv(tid, "bad_field")
        aum = u.div_he(head * au * days * 1000, 30416)
        fee = u.div_he(aum * rate, 100)
        over = aum > perm
        return {"task_id": tid, "status": "valid", "aum_c": aum, "fee_cents": fee, "over_cap": over, "cap_ok": not over}

    def fn_render_r2v3(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("inbound", "lots") if k not in d]
        if miss:
            return u.need(tid, miss)
        mats = ("CRT", "BATTERY", "PCB", "HG_LAMP")
        ib = d["inbound"]
        if type(ib) is not dict or len(ib) == 0:
            return u.inv(tid, "bad_field")
        in_map = {}
        for k in mats:
            if k in ib:
                v = u.int_in(ib[k], 0, 1000000000)
                if v is None:
                    return u.inv(tid, "bad_field")
                in_map[k] = v
            else:
                in_map[k] = 0
        for k in ib:
            if type(k) is not str or k not in mats:
                return u.inv(tid, "bad_field")
        lots = d["lots"]
        if type(lots) is not list or len(lots) < 1 or len(lots) > 200:
            return u.inv(tid, "bad_field")
        tot = {k: 0 for k in mats}
        allc = True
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
            tot[mat] += lbs
            if not cert:
                allc = False
        bij = bool(allc and all(tot[k] == in_map[k] for k in mats))
        return {"task_id": tid, "status": "valid", "totals": {k: tot[k] for k in mats},
                "total_inbound": sum(in_map.values()), "total_lots": sum(tot.values()),
                "all_certified": allc, "bijection_ok": bij}

    RENDER_FNS = {
        "mfg-poultry-house-nh3-water-feed": fn_render_poultry,
        "mfg-prescribed-burn-rx-window-qa": fn_render_burn,
        "mfg-pretreatment-siu-categorical": fn_render_siu,
        "mfg-public-lands-grazing-aum-bill": fn_render_grazing,
        "mfg-r2v3-ewaste-downstream-mass": fn_render_r2v3,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_radon(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        miss = [k for k in ("cfm", "vac") if d.get(k) is None]
        j = d.get("log") is not None
        c = d.get("log_csv") is not None
        if not j and not c: miss += ["log", "log_csv"]
        if miss: return u.need(tid, miss)
        cfm = u.int_in(d["cfm"], 10, 100000)
        vac = u.int_in(d["vac"], 1, 100000)
        if cfm is None or vac is None: return u.inv(tid, "invalid_input")
        vals = []
        if j:
            a = d["log"]
            if not isinstance(a, list) or len(a) < 60 or len(a) > 5000: return u.inv(tid, "invalid_input")
            for x in a:
                if isinstance(x, bool) or not isinstance(x, int) or x < 0 or x > 9999: return u.inv(tid, "invalid_input")
                vals.append(x)
        else:
            raw = d["log_csv"]
            if not isinstance(raw, str): return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("p",), max_rows=5000)
            if rows is None or len(rows) < 60: return u.inv(tid, "invalid_input")
            for r in rows:
                if not isinstance(r, list) or len(r) != 1: return u.inv(tid, "invalid_input")
                v = u.csv_int(r[0], 0, 9999)
                if v is None: return u.inv(tid, "invalid_input")
                vals.append(v)
        s = vals[12:60]
        m = u.div_he(sum(s) * 100, 48)
        return {"task_id": tid, "status": "valid", "mean_pci_x100": m, "under4": m < 400, "under2": m < 200, "fan_cfm": cfm, "vac_pa": vac}

    def fn_render_ras(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        miss = [k for k in ("biomass_kg", "feed_kg_day", "protein_pct", "vtr_x100") if d.get(k) is None]
        if miss: return u.need(tid, miss)
        b = u.int_in(d["biomass_kg"], 1, 1000000000)
        f = u.int_in(d["feed_kg_day"], 1, 1000000000)
        p = u.int_in(d["protein_pct"], 1, 100)
        v = u.int_in(d["vtr_x100"], 1, 100000)
        if b is None or f is None or p is None or v is None: return u.inv(tid, "invalid_input")
        tan = f * p * 92
        return {"task_id": tid, "status": "valid", "tan_g_day_x100": tan, "media_m2_x100": u.div_he(tan * 100, v), "lox_o2_kg_day_x100": f * 40 + b}

    def fn_render_reforest(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        miss = [k for k in ("row_in", "within_in", "floor_pct", "tray_size") if d.get(k) is None]
        pj = d.get("plots") is not None
        pc = d.get("plots_csv") is not None
        if not pj and not pc: miss += ["plots", "plots_csv"]
        if miss: return u.need(tid, miss)
        row = u.int_in(d["row_in"], 1, 1000)
        within = u.int_in(d["within_in"], 1, 1000)
        floor = u.int_in(d["floor_pct"], 1, 100)
        tray = u.int_in(d["tray_size"], 1, 10000)
        if row is None or within is None or floor is None or tray is None: return u.inv(tid, "invalid_input")
        live = 0
        total = 0
        if pj:
            g = d["plots"]
            if not isinstance(g, list) or len(g) < 1 or len(g) > 50: return u.inv(tid, "invalid_input")
            for it in g:
                if not isinstance(it, dict): return u.inv(tid, "invalid_input")
                lv = u.int_in(it.get("l"), 0, 1000000000)
                tt = u.int_in(it.get("t"), 0, 1000000000)
                if lv is None or tt is None or tt <= 0 or lv > tt: return u.inv(tid, "invalid_input")
                live += lv
                total += tt
        else:
            raw = d["plots_csv"]
            if not isinstance(raw, str): return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("l", "t"), max_rows=50)
            if rows is None or len(rows) < 1: return u.inv(tid, "invalid_input")
            for rec in rows:
                if not isinstance(rec, list) or len(rec) != 2: return u.inv(tid, "invalid_input")
                lv = u.csv_int(rec[0], 0, 1000000000)
                tt = u.csv_int(rec[1], 0, 1000000000)
                if lv is None or tt is None or tt <= 0 or lv > tt: return u.inv(tid, "invalid_input")
                live += lv
                total += tt
        if total <= 0: return u.inv(tid, "invalid_input")
        tpa = u.div_he(43560 * 144, row * within)
        surv = u.div_he(live * 10000, total)
        live_tpa = u.div_he(tpa * live * 100, total)
        target = tpa * floor
        deficit = target - live_tpa
        if deficit < 0: deficit = 0
        trays = (deficit + 100 * tray - 1) // (100 * tray) if deficit > 0 else 0
        return {"task_id": tid, "status": "valid", "trees_per_acre": tpa, "survival_pct_x100": surv, "live_tpa_x100": live_tpa, "target_tpa_x100": target, "replant_trays": trays, "meets_floor": live_tpa >= target}

    def fn_render_reineke(tid, d, u):
        import math
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        miss = [k for k in ("tpa", "ba_x100", "max_sdi", "target_pct") if d.get(k) is None]
        if miss: return u.need(tid, miss)
        tpa = u.int_in(d["tpa"], 1, 100000)
        ba = u.int_in(d["ba_x100"], 1, 1000000000000)
        mx = u.int_in(d["max_sdi"], 100, 1000)
        pct = u.int_in(d["target_pct"], 1, 100)
        if tpa is None or ba is None or mx is None or pct is None: return u.inv(tid, "invalid_input")
        dq = math.isqrt(u.div_he(ba * 100000000, 5454 * tpa))
        if dq <= 0: return u.inv(tid, "invalid_input")
        lim = (10 ** 237) * pow(dq, 321)
        lo = 0
        hi = 1
        while pow(hi, 200) <= lim: hi *= 2
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if pow(mid, 200) <= lim: lo = mid
            else: hi = mid
        f = lo
        if f <= 0: return u.inv(tid, "invalid_input")
        sdi = u.div_he(tpa * f, 10000)
        mp = u.div_he(sdi * 100, mx)
        target_tpa = u.div_he(mx * pct * 10000, f)
        cut = tpa - target_tpa
        if cut < 0: cut = 0
        return {"task_id": tid, "status": "valid", "dq_in_x100": dq, "sdi_x100": sdi, "max_sdi_pct_x100": mp, "target_tpa": target_tpa, "trees_to_cut": cut}

    def fn_render_remed(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        keys = ("area_sqft", "clean_in", "nonhaz_in", "haz_in", "density_lb_cy", "scale_tons_x10", "manifest_tons_x10", "tol_pct_x10")
        miss = [k for k in keys if d.get(k) is None]
        if miss: return u.need(tid, miss)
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

    RENDER_FNS = {
        "mfg-radon-ssd-mitigation-log-qa": fn_render_radon,
        "mfg-ras-aquaculture-tan-biofilter": fn_render_ras,
        "mfg-reforestation-survival-replant": fn_render_reforest,
        "mfg-reineke-sdi-stand-thinning": fn_render_reineke,
        "mfg-remediation-soil-grid-tonnage": fn_render_remed,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_silage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("site_id", "width_ft", "length_ft", "height_ft", "weight_tons", "dm_pct", "herd", "intake_lb_dm")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        w = u.int_in(d["width_ft"], 1, 500)
        l = u.int_in(d["length_ft"], 1, 2000)
        h = u.int_in(d["height_ft"], 1, 100)
        wt = u.int_in(d["weight_tons"], 1, 100000)
        dm = u.int_in(d["dm_pct"], 1, 100)
        herd = u.int_in(d["herd"], 1, 100000)
        intake = u.int_in(d["intake_lb_dm"], 1, 200)
        if None in (w, l, h, wt, dm, herd, intake):
            return u.inv(tid, "bad_input")
        vol = w * l * h
        lb = wt * 2000
        asfed = u.div_he(lb, vol)
        dmden = u.div_he(lb * dm, vol * 100)
        daily = herd * intake
        days = u.div_he(lb * dm, daily * 100)
        face = u.div_he(daily * 1200 * vol, dm * w * h * lb)
        return {"task_id": tid, "status": "valid", "as_fed_density_lb_cuft": asfed, "dm_density_lb_cuft": dmden, "face_inches_day": face, "days": days, "density_ok": dmden >= 15, "face_ok": face >= 6}

    def fn_render_swe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("site_id", "efficiency_pct", "reservoir_af", "senior_pct")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        eff = u.int_in(d["efficiency_pct"], 0, 100)
        res = u.int_in(d["reservoir_af"], 0, 100000000)
        sp = u.int_in(d["senior_pct"], 0, 100)
        if None in (eff, res, sp):
            return u.inv(tid, "bad_input")
        sum_s = 0
        sum_n = 0
        cnt = 0
        if d.get("swe_csv") is not None:
            raw = d["swe_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("elev_ft", "swe_in", "normal_in", "acres"), max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) < 4:
                    return u.inv(tid, "bad_input")
                e = u.csv_int(row[0], 0, 20000)
                s = u.csv_int(row[1], 0, 1000)
                n = u.csv_int(row[2], 1, 1000)
                a = u.csv_int(row[3], 1, 10000000)
                if None in (e, s, n, a):
                    return u.inv(tid, "bad_input")
                sum_s += s * a
                sum_n += n * a
                cnt += 1
        elif d.get("stations") is not None:
            rows = d["stations"]
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                e = u.int_in(row.get("elev_ft"), 0, 20000)
                s = u.int_in(row.get("swe_in"), 0, 1000)
                n = u.int_in(row.get("normal_in"), 1, 1000)
                a = u.int_in(row.get("acres"), 1, 10000000)
                if None in (e, s, n, a):
                    return u.inv(tid, "bad_input")
                sum_s += s * a
                sum_n += n * a
                cnt += 1
        else:
            return u.need(tid, ["swe_csv"])
        if sum_n <= 0:
            return u.inv(tid, "bad_input")
        pct = u.div_he(sum_s * 100, sum_n)
        fc = u.div_he(sum_s * eff, 1200)
        avail = res if res < fc else fc
        sen = u.div_he(avail * sp, 100)
        jun = avail - sen
        return {"task_id": tid, "status": "valid", "station_count": cnt, "swe_pct_normal": pct, "forecast_af": fc, "available_af": avail, "senior_af": sen, "junior_af": jun}

    def fn_render_awc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("site_id", "awc_centi", "root_ft", "mad_pct", "etc_centi", "depletion_centi", "start_date")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        awc = u.int_in(d["awc_centi"], 1, 1000)
        root = u.int_in(d["root_ft"], 1, 20)
        mad = u.int_in(d["mad_pct"], 1, 100)
        etc = u.int_in(d["etc_centi"], 1, 1000)
        dep = u.int_in(d["depletion_centi"], 0, 100000)
        dt = u.parse_date(d["start_date"])
        if None in (awc, root, mad, etc, dep, dt):
            return u.inv(tid, "bad_input")
        raw = u.div_he(mad * awc * root, 100)
        if dep >= raw:
            days = 0
            deficit = True
        else:
            need = raw - dep
            days = (need + etc - 1) // etc
            deficit = False
        return {"task_id": tid, "status": "valid", "raw_centi": raw, "trigger_days": days, "trigger_date_ordinal": dt.toordinal() + days, "deficit": deficit}

    def fn_render_lime(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("site_id", "enp_pct")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        enp = u.int_in(d["enp_pct"], 1, 100)
        if enp is None:
            return u.inv(tid, "bad_input")
        col_order = ("buffer_ph_x10", "cec_tenths", "ca_tenths", "mg_tenths", "k_tenths")
        tot_b = 0
        tot_c = 0
        tot_r = 0
        cnt = 0
        if d.get("soil_csv") is not None:
            raw = d["soil_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, col_order, max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) < 5:
                    return u.inv(tid, "bad_input")
                bp = u.csv_int(row[0], 30, 80)
                cec = u.csv_int(row[1], 1, 1000)
                ca = u.csv_int(row[2], 0, 2000)
                mg = u.csv_int(row[3], 0, 1000)
                k = u.csv_int(row[4], 0, 1000)
                if None in (bp, cec, ca, mg, k):
                    return u.inv(tid, "bad_input")
                tot_b += ca + mg + k
                tot_c += cec
                if bp < 68:
                    tot_r += (68 - bp) * 2
                cnt += 1
        elif d.get("samples") is not None:
            rows = d["samples"]
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                bp = u.int_in(row.get("buffer_ph_x10"), 30, 80)
                cec = u.int_in(row.get("cec_tenths"), 1, 1000)
                ca = u.int_in(row.get("ca_tenths"), 0, 2000)
                mg = u.int_in(row.get("mg_tenths"), 0, 1000)
                k = u.int_in(row.get("k_tenths"), 0, 1000)
                if None in (bp, cec, ca, mg, k):
                    return u.inv(tid, "bad_input")
                tot_b += ca + mg + k
                tot_c += cec
                if bp < 68:
                    tot_r += (68 - bp) * 2
                cnt += 1
        else:
            return u.need(tid, ["soil_csv"])
        if tot_c <= 0:
            return u.inv(tid, "bad_input")
        bs = u.div_he(tot_b * 100, tot_c)
        lime_h = u.div_he(tot_r * 10, cnt)
        prod_h = u.div_he(tot_r * 1000, cnt * enp)
        return {"task_id": tid, "status": "valid", "sample_count": cnt, "bs_pct": bs, "lime_hundredths_ton_ac": lime_h, "product_hundredths_ton_ac": prod_h}

    def fn_render_decomm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("site_id", "mw", "pads", "piles", "acres", "mod_tons", "cu_lb", "al_lb")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        mw = u.int_in(d["mw"], 1, 2000)
        pads = u.int_in(d["pads"], 0, 100000)
        piles = u.int_in(d["piles"], 0, 1000000)
        acres = u.int_in(d["acres"], 0, 1000000)
        mods = u.int_in(d["mod_tons"], 0, 1000000)
        cu = u.int_in(d["cu_lb"], 0, 1000000000)
        al = u.int_in(d["al_lb"], 0, 1000000000)
        if None in (mw, pads, piles, acres, mods, cu, al):
            return u.inv(tid, "bad_input")
        demo = mw * 120000 + piles * 450 + pads * 900
        crush = pads * 1200
        recycle = mods * 300
        reclaim = acres * 8000
        salvage = cu * 2 + al + piles * 40
        bond = demo + crush + recycle + reclaim - salvage
        return {"task_id": tid, "status": "valid", "demo_cost": demo, "crush_cost": crush, "recycle_cost": recycle, "reclaim_cost": reclaim, "salvage_credit": salvage, "bond_est": bond}

    RENDER_FNS = {
        "mfg-silage-bunker-density-feedout": fn_render_silage,
        "mfg-snotel-swe-basin-allocation": fn_render_swe,
        "mfg-soil-awc-mad-irrig-trigger": fn_render_awc,
        "mfg-soil-cec-lime-buffer-ph": fn_render_lime,
        "mfg-solar-wind-decomm-bond-calc": fn_render_decomm,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_pte(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"units"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        if "units" not in d:
            return u.need(tid, ["units"])
        units = d.get("units")
        if not isinstance(units, list) or len(units) < 1 or len(units) > 50:
            return u.inv(tid, "bad_units")
        keys = ("id", "nox", "voc", "pm", "hap", "cap")
        norm = []
        for it in units:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_unit")
            for k in it:
                if k not in keys:
                    return u.inv(tid, "bad_unit")
            for k in keys:
                if k not in it:
                    return u.inv(tid, "bad_unit")
            uid = u.str_id(it.get("id"))
            if uid is None:
                return u.inv(tid, "bad_unit")
            vals = []
            for k in ("nox", "voc", "pm", "hap", "cap"):
                v = u.int_in(it.get(k), 0, 1000000000)
                if v is None:
                    return u.inv(tid, "bad_unit")
                vals.append(v)
            if vals[4] < 1:
                return u.inv(tid, "bad_cap")
            norm.append((uid, vals[0], vals[1], vals[2], vals[3], vals[4]))
        totals = [0, 0, 0, 0]
        out_units = []
        alerts = []
        for uid, nox, voc, pm, hap, cap in norm:
            total = nox + voc + pm + hap
            totals[0] += nox
            totals[1] += voc
            totals[2] += pm
            totals[3] += hap
            alert = total * 100 > cap * 80
            if alert:
                alerts.append(uid)
            out_units.append({"id": uid, "total": total, "cap": cap, "alert": alert})
        grand = totals[0] + totals[1] + totals[2] + totals[3]
        return {
            "task_id": tid,
            "status": "valid",
            "totals": {"nox": totals[0], "voc": totals[1], "pm": totals[2], "hap": totals[3]},
            "total": grand,
            "units": out_units,
            "alerts": alerts,
        }

    def fn_render_tmdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"q_up", "c_up", "q_eff", "c_eff", "wqs_cmc", "wqs_ccc", "wla"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        reqs = ("q_up", "c_up", "q_eff", "c_eff", "wqs_cmc", "wqs_ccc", "wla")
        missing = [k for k in reqs if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        q_up = u.int_in(d.get("q_up"), 1, 1000000000)
        c_up = u.int_in(d.get("c_up"), 0, 1000000000)
        q_eff = u.int_in(d.get("q_eff"), 1, 1000000000)
        c_eff = u.int_in(d.get("c_eff"), 0, 1000000000)
        wmc = u.int_in(d.get("wqs_cmc"), 0, 1000000000)
        wcc = u.int_in(d.get("wqs_ccc"), 0, 1000000000)
        wla = u.int_in(d.get("wla"), 0, 1000000000)
        if None in (q_up, c_up, q_eff, c_eff, wmc, wcc, wla):
            return u.inv(tid, "bad_number")
        num = q_up * c_up + q_eff * c_eff
        den = q_up + q_eff
        mix = u.div_he(num, den)
        acute = num <= wmc * den
        chronic = num <= wcc * den
        wla_ok = num <= wla * den
        return {
            "task_id": tid,
            "status": "valid",
            "mix_num": num,
            "mix_den": den,
            "mix": mix,
            "acute_ok": acute,
            "chronic_ok": chronic,
            "wla_ok": wla_ok,
            "compliant": acute and chronic and wla_ok,
        }

    def fn_render_trail(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"stations"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        if "stations" not in d:
            return u.need(tid, ["stations"])
        stations = d.get("stations")
        if not isinstance(stations, list) or len(stations) < 1 or len(stations) > 50:
            return u.inv(tid, "bad_stations")
        keys = ("seg_ft", "run_bp", "cross_bp", "tread_in", "span_ft", "load_lb", "rated_lb")
        out = []
        flags = 0
        all_ok = True
        idx = 0
        for it in stations:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_station")
            for k in it:
                if k not in keys:
                    return u.inv(tid, "bad_station")
            for k in keys:
                if k not in it:
                    return u.inv(tid, "bad_station")
            seg = u.int_in(it.get("seg_ft"), 1, 100000)
            run = u.int_in(it.get("run_bp"), 0, 100000)
            cross = u.int_in(it.get("cross_bp"), 0, 100000)
            tread = u.int_in(it.get("tread_in"), 0, 10000)
            span = u.int_in(it.get("span_ft"), 0, 100000)
            load = u.int_in(it.get("load_lb"), 0, 1000000000)
            rated = u.int_in(it.get("rated_lb"), 0, 1000000000)
            if None in (seg, run, cross, tread, span, load, rated):
                return u.inv(tid, "bad_station")
            grade_ok = True
            if run > 833:
                grade_ok = False
            elif run > 500 and seg > 30:
                grade_ok = False
            cross_flag = cross >= 500
            if cross_flag:
                flags += 1
            tread_ok = tread >= 36
            load_ok = True
            if span > 0 and load > rated:
                load_ok = False
            ok = grade_ok and tread_ok and load_ok and not cross_flag
            if not ok:
                all_ok = False
            out.append({
                "idx": idx,
                "grade_ok": grade_ok,
                "cross_flag": cross_flag,
                "tread_ok": tread_ok,
                "load_ok": load_ok,
                "ok": ok,
            })
            idx += 1
        return {"task_id": tid, "status": "valid", "stations": out, "all_ok": all_ok, "flags": flags}

    def fn_render_pcb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"ppm", "out_date", "manifest_date"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        reqs = ("ppm", "out_date", "manifest_date")
        missing = [k for k in reqs if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        ppm = u.int_in(d.get("ppm"), 0, 1000000)
        if ppm is None:
            return u.inv(tid, "bad_ppm")
        out = u.parse_date(d.get("out_date"))
        man = u.parse_date(d.get("manifest_date"))
        if out is None or man is None:
            return u.inv(tid, "bad_date")
        if man < out:
            return u.inv(tid, "date_order")
        if ppm < 50:
            cls = "non_pcb"
        elif ppm < 500:
            cls = "pcb_contaminated"
        else:
            cls = "pcb_equipment"
        days = (man - out).days
        within = days <= 365
        return {
            "task_id": tid,
            "status": "valid",
            "ppm": ppm,
            "class": cls,
            "days_stored": days,
            "within_1yr": within,
            "disposal_ok": within,
        }

    def fn_render_turf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"blocks"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        if "blocks" not in d:
            return u.need(tid, ["blocks"])
        blocks = d.get("blocks")
        if not isinstance(blocks, list) or len(blocks) < 1 or len(blocks) > 50:
            return u.inv(tid, "bad_blocks")
        keys = ("pre", "post", "rest", "season")
        req_days = {"spring": 14, "summer": 21, "fall": 28, "winter": 45}
        out = []
        all_ok = True
        idx = 0
        for it in blocks:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_block")
            for k in it:
                if k not in keys:
                    return u.inv(tid, "bad_block")
            for k in keys:
                if k not in it:
                    return u.inv(tid, "bad_block")
            pre = u.int_in(it.get("pre"), 1, 100000)
            post = u.int_in(it.get("post"), 0, 100000)
            rest = u.int_in(it.get("rest"), 0, 100000)
            if None in (pre, post, rest):
                return u.inv(tid, "bad_block")
            season = it.get("season")
            if not isinstance(season, str) or season not in req_days:
                return u.inv(tid, "bad_season")
            rule_ok = 3 * post >= 2 * pre
            rest_ok = rest >= req_days[season]
            ok = rule_ok and rest_ok
            if not ok:
                all_ok = False
            out.append({"idx": idx, "rule_ok": rule_ok, "rest_ok": rest_ok, "ok": ok})
            idx += 1
        return {"task_id": tid, "status": "valid", "blocks": out, "all_ok": all_ok}

    RENDER_FNS = {
        "mfg-title-v-rolling-12mo-pte": fn_render_pte,
        "mfg-tmdl-mixing-zone-mass-bal": fn_render_tmdl,
        "mfg-trail-ada-grade-culvert-audit": fn_render_trail,
        "mfg-tsca-pcb-transformer-40cfr761": fn_render_pcb,
        "mfg-turf-gdd-mow-paddock-rest": fn_render_turf,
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
