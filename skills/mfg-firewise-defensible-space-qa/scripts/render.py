#!/usr/bin/env python3
"""Deterministic renderer for mfg-firewise-defensible-space-qa."""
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
  "mfg-firewise-defensible-space-qa": "mfg-firewise-defensible-space-qa",
  "mfg-flare-thermal-ox-dre-nhv": "mfg-flare-thermal-ox-dre-nhv",
  "mfg-foodwaste-depack-tipfee-tie": "mfg-foodwaste-depack-tipfee-tie",
  "mfg-forest-carbon-allometric-tco2": "mfg-forest-carbon-allometric-tco2",
  "mfg-fsma-ag-water-ecoli-gm-stv": "mfg-fsma-ag-water-ecoli-gm-stv",
  "mfg-hydrocooler-78-cooling-btu": "mfg-hydrocooler-78-cooling-btu",
  "mfg-hydroponic-ab-stock-ec-ppm": "mfg-hydroponic-ab-stock-ec-ppm",
  "mfg-invasive-herbicide-polygon-log": "mfg-invasive-herbicide-polygon-log",
  "mfg-irrig-pump-wire-to-water-eff": "mfg-irrig-pump-wire-to-water-eff",
  "mfg-irrigation-sar-leaching-frac": "mfg-irrigation-sar-leaching-frac",
  "mfg-isco-oxidant-stoich-dose": "mfg-isco-oxidant-stoich-dose",
  "mfg-jar-test-alum-coagulant-opt": "mfg-jar-test-alum-coagulant-opt",
  "mfg-lab-edv-ms-msd-rpd-holdtime": "mfg-lab-edv-ms-msd-rpd-holdtime",
  "mfg-landfill-airspace-compaction": "mfg-landfill-airspace-compaction",
  "mfg-landfill-gas-nmoc-tier2-qa": "mfg-landfill-gas-nmoc-tier2-qa",
  "mfg-layer-flock-henday-packout": "mfg-layer-flock-henday-packout",
  "mfg-ldar-method21-leak-repair": "mfg-ldar-method21-leak-repair",
  "mfg-livestock-trailer-tqa-density": "mfg-livestock-trailer-tqa-density",
  "mfg-logging-bmp-waterbar-culvert": "mfg-logging-bmp-waterbar-culvert",
  "mfg-maple-sugarbush-tap-brix86": "mfg-maple-sugarbush-tap-brix86"
}
REQ_FIELDS = {
  "mfg-firewise-defensible-space-qa": [
    "parcel_id",
    "slope_pct",
    "zone0_ok",
    "zone1_ok",
    "zone2_ok"
  ],
  "mfg-flare-thermal-ox-dre-nhv": [
    "ch4_pct",
    "c2h6_pct",
    "comb_temp_f",
    "inlet_thc_ppm",
    "outlet_thc_ppm"
  ],
  "mfg-foodwaste-depack-tipfee-tie": [
    "load_id",
    "gross_lbs",
    "contamination_lbs",
    "reject_threshold_pct",
    "tip_rate_cents_per_ton",
    "surcharge_cents"
  ],
  "mfg-forest-carbon-allometric-tco2": [
    "plot_id",
    "dbh_in",
    "species_group",
    "trees",
    "buffer_pct"
  ],
  "mfg-fsma-ag-water-ecoli-gm-stv": [
    "site_id",
    "dieoff_days"
  ],
  "mfg-hydrocooler-78-cooling-btu": [
    "lbs_hr",
    "field_temp_f",
    "target_temp_f",
    "resp_btu_ton_hr"
  ],
  "mfg-hydroponic-ab-stock-ec-ppm": [
    "n_ppm",
    "p_ppm",
    "k_ppm",
    "ca_ppm",
    "mg_ppm",
    "s_ppm",
    "alk_ppm",
    "tank_l",
    "ratio"
  ],
  "mfg-invasive-herbicide-polygon-log": [
    "polys",
    "mix_oz",
    "spray_oz",
    "mix_pct_bp",
    "buffer_ft",
    "aquatic"
  ],
  "mfg-irrig-pump-wire-to-water-eff": [
    "gpm",
    "tdh_ft",
    "kwh_hr",
    "diesel_gph",
    "rate_cents_kwh",
    "diesel_cents_gal"
  ],
  "mfg-irrigation-sar-leaching-frac": [
    "ca_meq",
    "mg_meq",
    "na_meq",
    "ecw_centi",
    "ece_centi"
  ],
  "mfg-isco-oxidant-stoich-dose": [
    "area_ft2",
    "thickness_ft",
    "porosity_pct",
    "pce_kg",
    "tce_kg",
    "soil_tons",
    "nod_g_per_kg",
    "solution_pct"
  ],
  "mfg-jar-test-alum-coagulant-opt": [
    "target_ntu",
    "raw_uv",
    "min_removal_pct",
    "flow_mgd",
    "liquid_pct"
  ],
  "mfg-lab-edv-ms-msd-rpd-holdtime": [
    "hold_days_limit"
  ],
  "mfg-landfill-airspace-compaction": [
    "waste_tons",
    "void_cy",
    "cover_soil_cy",
    "annual_tons",
    "remaining_airspace_cy"
  ],
  "mfg-landfill-gas-nmoc-tier2-qa": [
    "nmoc_ppm",
    "gas_flow_scfm",
    "flare_scfm"
  ],
  "mfg-layer-flock-henday-packout": [
    "hens",
    "cum_eggs"
  ],
  "mfg-ldar-method21-leak-repair": [
    "as_of"
  ],
  "mfg-livestock-trailer-tqa-density": [
    "deck_sqft",
    "head_count",
    "avg_weight_lb",
    "temp_f",
    "humidity_pct"
  ],
  "mfg-logging-bmp-waterbar-culvert": [
    "slope_pct"
  ],
  "mfg-maple-sugarbush-tap-brix86": [
    "sap_gal",
    "brix"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-firewise-defensible-space-qa": [
    "parcel_id",
    "slope_pct",
    "trees",
    "trees_csv",
    "zone0_ok",
    "zone1_ok",
    "zone2_ok"
  ],
  "mfg-flare-thermal-ox-dre-nhv": [
    "c2h6_pct",
    "ch4_pct",
    "comb_temp_f",
    "dre_limit_pct",
    "inlet_thc_ppm",
    "outlet_thc_ppm"
  ],
  "mfg-foodwaste-depack-tipfee-tie": [
    "contamination_lbs",
    "gross_lbs",
    "load_id",
    "reject_threshold_pct",
    "surcharge_cents",
    "tip_rate_cents_per_ton"
  ],
  "mfg-forest-carbon-allometric-tco2": [
    "buffer_pct",
    "dbh_in",
    "plot_id",
    "species_group",
    "trees"
  ],
  "mfg-fsma-ag-water-ecoli-gm-stv": [
    "dieoff_days",
    "samples",
    "samples_csv",
    "site_id"
  ],
  "mfg-hydrocooler-78-cooling-btu": [
    "field_temp_f",
    "lbs_hr",
    "resp_btu_ton_hr",
    "target_temp_f"
  ],
  "mfg-hydroponic-ab-stock-ec-ppm": [
    "alk_ppm",
    "ca_ppm",
    "k_ppm",
    "mg_ppm",
    "n_ppm",
    "p_ppm",
    "ratio",
    "s_ppm",
    "tank_l"
  ],
  "mfg-invasive-herbicide-polygon-log": [
    "aquatic",
    "buffer_ft",
    "mix_oz",
    "mix_pct_bp",
    "polys",
    "spray_oz"
  ],
  "mfg-irrig-pump-wire-to-water-eff": [
    "diesel_cents_gal",
    "diesel_gph",
    "gpm",
    "kwh_hr",
    "rate_cents_kwh",
    "tdh_ft"
  ],
  "mfg-irrigation-sar-leaching-frac": [
    "ca_meq",
    "ece_centi",
    "ecw_centi",
    "mg_meq",
    "na_meq"
  ],
  "mfg-isco-oxidant-stoich-dose": [
    "area_ft2",
    "nod_g_per_kg",
    "pce_kg",
    "porosity_pct",
    "soil_tons",
    "solution_pct",
    "tce_kg",
    "thickness_ft"
  ],
  "mfg-jar-test-alum-coagulant-opt": [
    "flow_mgd",
    "jar_csv",
    "jars",
    "liquid_pct",
    "min_removal_pct",
    "raw_uv",
    "target_ntu"
  ],
  "mfg-lab-edv-ms-msd-rpd-holdtime": [
    "edd_csv",
    "edd_rows",
    "hold_days_limit"
  ],
  "mfg-landfill-airspace-compaction": [
    "annual_tons",
    "cover_soil_cy",
    "remaining_airspace_cy",
    "void_cy",
    "waste_tons"
  ],
  "mfg-landfill-gas-nmoc-tier2-qa": [
    "flare_scfm",
    "gas_flow_scfm",
    "nmoc_ppm",
    "well_csv",
    "wells"
  ],
  "mfg-layer-flock-henday-packout": [
    "cum_eggs",
    "hens",
    "rows",
    "rows_csv"
  ],
  "mfg-ldar-method21-leak-repair": [
    "as_of",
    "rows",
    "rows_csv"
  ],
  "mfg-livestock-trailer-tqa-density": [
    "avg_weight_lb",
    "deck_sqft",
    "head_count",
    "humidity_pct",
    "temp_f"
  ],
  "mfg-logging-bmp-waterbar-culvert": [
    "crossings",
    "crossings_csv",
    "slope_pct"
  ],
  "mfg-maple-sugarbush-tap-brix86": [
    "brix",
    "sap_gal",
    "trees",
    "trees_csv"
  ]
}.items()}
CSV_MODES = {
  "mfg-firewise-defensible-space-qa": [
    "trees",
    "trees_csv"
  ],
  "mfg-fsma-ag-water-ecoli-gm-stv": [
    "samples",
    "samples_csv"
  ],
  "mfg-jar-test-alum-coagulant-opt": [
    "jars",
    "jar_csv"
  ],
  "mfg-lab-edv-ms-msd-rpd-holdtime": [
    "edd_rows",
    "edd_csv"
  ],
  "mfg-landfill-gas-nmoc-tier2-qa": [
    "wells",
    "well_csv"
  ],
  "mfg-layer-flock-henday-packout": [
    "rows",
    "rows_csv"
  ],
  "mfg-ldar-method21-leak-repair": [
    "rows",
    "rows_csv"
  ],
  "mfg-logging-bmp-waterbar-culvert": [
    "crossings",
    "crossings_csv"
  ],
  "mfg-maple-sugarbush-tap-brix86": [
    "trees",
    "trees_csv"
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
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        has_j = payload.get(jf) is not None
        has_c = payload.get(cf) is not None
        if has_j and has_c:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in payload or payload[k] is None]
        if not has_j and not has_c:
            miss.append(cf if (cf in payload and jf not in payload) else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def render_firewise(tid, d, u):
        pid = u.str_id(d.get("parcel_id"), 80)
        slope = u.int_in(d.get("slope_pct"), 0, 100)
        z0, z1, z2 = d.get("zone0_ok"), d.get("zone1_ok"), d.get("zone2_ok")
        if pid is None or slope is None or not isinstance(z0, bool) or not isinstance(z1, bool) or not isinstance(z2, bool):
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("trees_csv") is not None:
            raw = d.get("trees_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("crown_ft", "spacing_ft", "ladder"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 3 or not all(isinstance(x, str) for x in r):
                    return u.inv(tid, "bad_input")
                c = u.csv_int(r[0], 1, 500)
                s = u.csv_int(r[1], 0, 500)
                l = u.csv_bool(r[2])
                if c is None or s is None or l is None:
                    return u.inv(tid, "bad_input")
                rows.append((s, l))
        else:
            trees = d.get("trees")
            if not isinstance(trees, (list, tuple)) or len(trees) < 1 or len(trees) > 50:
                return u.inv(tid, "bad_input")
            for r in trees:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                c = u.int_in(r.get("crown_ft"), 1, 500)
                s = u.int_in(r.get("spacing_ft"), 0, 500)
                l = r.get("ladder")
                if c is None or s is None or not isinstance(l, bool):
                    return u.inv(tid, "bad_input")
                rows.append((s, l))
        if not rows:
            return u.inv(tid, "bad_input")
        req = 10 if slope <= 20 else (20 if slope <= 40 else 30)
        spacing_ok = True
        ladder_ok = True
        for s, l in rows:
            if s < req:
                spacing_ok = False
            if l:
                ladder_ok = False
        zone_ok = z0 and z1 and z2
        comp = spacing_ok and ladder_ok and zone_ok
        return {"task_id": tid, "status": "valid", "required_sep_ft": req, "tree_count": len(rows), "spacing_ok": spacing_ok, "ladder_ok": ladder_ok, "zone_ok": zone_ok, "compliant": comp}

    def render_flare(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        reqs = ("ch4_pct", "c2h6_pct", "comb_temp_f", "inlet_thc_ppm", "outlet_thc_ppm")
        missing = [f for f in reqs if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        ch4 = u.int_in(d.get("ch4_pct"), 0, 100)
        c2 = u.int_in(d.get("c2h6_pct"), 0, 100)
        temp = u.int_in(d.get("comb_temp_f"), 500, 4000)
        inlet = u.int_in(d.get("inlet_thc_ppm"), 1, 1000000)
        outlet = u.int_in(d.get("outlet_thc_ppm"), 0, 1000000)
        lim = 98
        if d.get("dre_limit_pct") is not None:
            lim = u.int_in(d.get("dre_limit_pct"), 95, 100)
        if ch4 is None or c2 is None or temp is None or inlet is None or outlet is None or lim is None:
            return u.inv(tid, "bad_input")
        if ch4 + c2 > 100 or outlet > inlet:
            return u.inv(tid, "bad_input")
        nhv = u.div_he(ch4 * 1010 + c2 * 1760, 100)
        dre = u.div_he((inlet - outlet) * 100, inlet)
        nhv_ok = nhv >= 270
        temp_ok = temp >= 1500
        dre_ok = dre >= lim
        return {"task_id": tid, "status": "valid", "nhvcz_btu_scf": nhv, "dre_pct": dre, "dre_limit_pct": lim, "nhv_ok": nhv_ok, "temp_ok": temp_ok, "dre_ok": dre_ok, "compliant": nhv_ok and temp_ok and dre_ok}

    def render_depack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        reqs = ("load_id", "gross_lbs", "contamination_lbs", "reject_threshold_pct", "tip_rate_cents_per_ton", "surcharge_cents")
        missing = [f for f in reqs if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        lid = u.str_id(d.get("load_id"), 80)
        gross = u.int_in(d.get("gross_lbs"), 1, 200000)
        cont = u.int_in(d.get("contamination_lbs"), 0, 200000)
        thr = u.int_in(d.get("reject_threshold_pct"), 0, 100)
        rate = u.int_in(d.get("tip_rate_cents_per_ton"), 0, 1000000)
        sur = u.int_in(d.get("surcharge_cents"), 0, 1000000)
        if lid is None or gross is None or cont is None or thr is None or rate is None or sur is None:
            return u.inv(tid, "bad_input")
        if cont > gross:
            return u.inv(tid, "bad_input")
        cont_pct = u.div_he(cont * 100, gross)
        slurry = gross - cont
        accepted = cont_pct <= thr
        sur_app = 0 if accepted else sur
        tip = u.div_he(gross * rate, 2000) + sur_app
        return {"task_id": tid, "status": "valid", "contam_pct": cont_pct, "accepted": accepted, "slurry_centitons": u.div_he(slurry * 100, 2000), "residue_centitons": u.div_he(cont * 100, 2000), "surcharge_applied_cents": sur_app, "total_tip_cents": tip}

    def render_forest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        reqs = ("plot_id", "dbh_in", "species_group", "trees", "buffer_pct")
        missing = [f for f in reqs if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        pid = u.str_id(d.get("plot_id"), 80)
        dbh = u.int_in(d.get("dbh_in"), 1, 120)
        g = d.get("species_group")
        trees = u.int_in(d.get("trees"), 1, 100000)
        buf = u.int_in(d.get("buffer_pct"), 0, 40)
        if pid is None or dbh is None or trees is None or buf is None or not isinstance(g, str):
            return u.inv(tid, "bad_input")
        coeffs = {"pine": (11, 40), "oak": (16, 50), "mixed": (13, 45), "fir": (10, 35)}
        if g not in coeffs:
            return u.inv(tid, "bad_input")
        a, b = coeffs[g]
        per = u.div_he(a * dbh * dbh + b * dbh, 10)
        total = per * trees
        carbon = u.div_he(total, 2)
        co2e = u.div_he(carbon * 3667, 1000)
        deduct = u.div_he(co2e * buf, 100)
        net = co2e - deduct
        return {"task_id": tid, "status": "valid", "per_tree_biomass_kg": per, "total_biomass_kg": total, "carbon_kg": carbon, "co2e_kg": co2e, "buffer_deduction_kg": deduct, "net_co2e_kg": net, "tco2e_centi": u.div_he(net * 100, 1000)}

    def render_ecoli(tid, d, u):
        sid = u.str_id(d.get("site_id"), 80)
        days = u.int_in(d.get("dieoff_days"), 0, 60)
        if sid is None or days is None:
            return u.inv(tid, "bad_input")
        vals = []
        if d.get("samples_csv") is not None:
            raw = d.get("samples_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("ecoli",), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 1 or not isinstance(r[0], str):
                    return u.inv(tid, "bad_input")
                v = u.csv_int(r[0], 1, 1000000)
                if v is None:
                    return u.inv(tid, "bad_input")
                vals.append(v)
        else:
            arr = d.get("samples")
            if not isinstance(arr, (list, tuple)) or len(arr) < 1 or len(arr) > 50:
                return u.inv(tid, "bad_input")
            for x in arr:
                v = u.int_in(x, 1, 1000000)
                if v is None:
                    return u.inv(tid, "bad_input")
                vals.append(v)
        n = len(vals)
        prod = 1
        for v in vals:
            prod *= v
        lo, hi = 0, max(vals)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if pow(mid, n) <= prod:
                lo = mid
            else:
                hi = mid - 1
        gm = lo
        sv = sorted(vals)
        rank = (9 * n + 9) // 10
        if rank < 1:
            rank = 1
        if rank > n:
            rank = n
        stv = sv[rank - 1]
        gm_ok = gm <= 126
        stv_ok = stv <= 410
        eff = gm
        req_days = 0
        while eff > 126 and req_days < 120:
            eff = u.div_he(eff * 1000, 3162)
            req_days += 1
        eff_alloc = gm
        for _ in range(days):
            eff_alloc = u.div_he(eff_alloc * 1000, 3162)
        return {"task_id": tid, "status": "valid", "sample_count": n, "gm_cfu": gm, "stv_cfu": stv, "gm_ok": gm_ok, "stv_ok": stv_ok, "dieoff_required_days": req_days, "effective_gm_cfu": eff_alloc, "dieoff_ok": eff_alloc <= 126, "compliant": gm_ok and stv_ok}

    RENDER_FNS = {
        "mfg-firewise-defensible-space-qa": render_firewise,
        "mfg-flare-thermal-ox-dre-nhv": render_flare,
        "mfg-foodwaste-depack-tipfee-tie": render_depack,
        "mfg-forest-carbon-allometric-tco2": render_forest,
        "mfg-fsma-ag-water-ecoli-gm-stv": render_ecoli,
    }
    return RENDER_FNS


def _init_b1():
    def render_hydrocooler(tid, d, u):
        lbs = u.int_in(d["lbs_hr"], 1, 200000)
        field_t = u.int_in(d["field_temp_f"], 32, 130)
        target_t = u.int_in(d["target_temp_f"], 32, 80)
        resp = u.int_in(d["resp_btu_ton_hr"], 0, 20000)
        if lbs is None or field_t is None or target_t is None or resp is None:
            return u.inv(tid, "bad_value")
        if target_t > field_t:
            return u.inv(tid, "temp_order")
        delta = field_t - target_t
        sensible = u.div_he(lbs * 85 * delta, 100)
        respiration = u.div_he(lbs * resp, 2000)
        total = sensible + respiration
        cooling = u.div_he(total, 12000)
        dwell = u.div_he(7 * delta, 8)
        return {"task_id": tid, "status": "valid", "sensible_btu_hr": sensible,
                "respiration_btu_hr": respiration, "total_btu_hr": total,
                "cooling_tons": cooling, "dwell_minutes": dwell}

    def render_hydro_ab(tid, d, u):
        n = u.int_in(d["n_ppm"], 0, 1000)
        p = u.int_in(d["p_ppm"], 0, 1000)
        k = u.int_in(d["k_ppm"], 0, 2000)
        ca = u.int_in(d["ca_ppm"], 0, 1000)
        mg = u.int_in(d["mg_ppm"], 0, 1000)
        s = u.int_in(d["s_ppm"], 0, 1000)
        alk = u.int_in(d["alk_ppm"], 0, 2000)
        tank = u.int_in(d["tank_l"], 1, 100000)
        ratio = u.int_in(d["ratio"], 1, 1000)
        if n is None or p is None or k is None or ca is None or mg is None or s is None or alk is None or tank is None or ratio is None:
            return u.inv(tid, "bad_value")
        if k * 31 < p * 39:
            return u.inv(tid, "k_low")
        vol = tank * ratio
        ca_g = u.div_he(ca * vol * 164, 40 * 1000)
        kno3_g = u.div_he((k * 31 - p * 39) * vol * 101, 31 * 39 * 1000)
        kh2po4_g = u.div_he(p * vol * 136, 31 * 1000)
        mgso4_g = u.div_he(mg * vol * 120, 24 * 1000)
        bicarb = u.div_he(alk * 61, 50)
        s_sup = u.div_he(mg * 4, 3)
        return {"task_id": tid, "status": "valid", "ca_no3_g": ca_g, "kno3_g": kno3_g,
                "kh2po4_g": kh2po4_g, "mgso4_g": mgso4_g, "tank_a_g": ca_g,
                "tank_b_g": kno3_g + kh2po4_g + mgso4_g, "bicarb_ppm": bicarb,
                "s_supplied_ppm": s_sup, "s_gap_ppm": s - s_sup}

    def render_invasive(tid, d, u):
        polys = d["polys"]
        if not isinstance(polys, list) or len(polys) == 0 or len(polys) > 50:
            return u.inv(tid, "bad_polys")
        groups = {}
        total = 0
        for item in polys:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_polys")
            for k in item:
                if not isinstance(k, str) or k not in ("sp", "me", "ac"):
                    return u.inv(tid, "bad_polys")
            if "sp" not in item or "me" not in item or "ac" not in item:
                return u.inv(tid, "bad_polys")
            sp = u.str_id(item["sp"], 40)
            me = u.str_id(item["me"], 40)
            ac = u.int_in(item["ac"], 1, 1000000)
            if sp is None or me is None or ac is None:
                return u.inv(tid, "bad_polys")
            key = (sp, me)
            groups[key] = groups.get(key, 0) + ac
            total += ac
        mix_oz = u.int_in(d["mix_oz"], 0, 1000000)
        spray_oz = u.int_in(d["spray_oz"], 0, 1000000)
        pct = u.int_in(d["mix_pct_bp"], 0, 10000)
        buffer_ft = u.int_in(d["buffer_ft"], 0, 10000)
        aquatic = u.int_in(d["aquatic"], 0, 1)
        if mix_oz is None or spray_oz is None or pct is None or buffer_ft is None or aquatic is None:
            return u.inv(tid, "bad_value")
        ordered = sorted(groups.keys())
        out_groups = [{"sp": sp, "me": me, "ac": groups[(sp, me)]} for (sp, me) in ordered]
        conc_mixed = u.div_he(mix_oz * pct, 10000)
        conc_sprayed = u.div_he(spray_oz * pct, 10000)
        required = 50 if aquatic == 1 else 100
        return {"task_id": tid, "status": "valid", "groups": out_groups,
                "total_acres_milli": total, "tank_delta_oz": mix_oz - spray_oz,
                "conc_mixed_oz": conc_mixed, "conc_sprayed_oz": conc_sprayed,
                "conc_delta_oz": conc_mixed - conc_sprayed,
                "required_buffer_ft": required,
                "buffer_ok": 1 if buffer_ft >= required else 0,
                "reconciled": 1 if mix_oz == spray_oz else 0}

    def render_irrig_pump(tid, d, u):
        gpm = u.int_in(d["gpm"], 1, 50000)
        tdh = u.int_in(d["tdh_ft"], 1, 1000)
        kwh = u.int_in(d["kwh_hr"], 0, 20000)
        diesel = u.int_in(d["diesel_gph"], 0, 2000)
        rate = u.int_in(d["rate_cents_kwh"], 1, 100)
        dprice = u.int_in(d["diesel_cents_gal"], 1, 3000)
        if gpm is None or tdh is None or kwh is None or diesel is None or rate is None or dprice is None:
            return u.inv(tid, "bad_value")
        if kwh == 0 and diesel == 0:
            return u.inv(tid, "no_energy")
        if kwh > 0 and diesel > 0:
            return u.inv(tid, "energy_conflict")
        whp_milli = u.div_he(gpm * tdh * 1000, 3960)
        if kwh > 0:
            eff = u.div_he(gpm * tdh * 2545 * 100, 3960 * kwh * 3412)
            cost_hr = kwh * rate
        else:
            eff = u.div_he(gpm * tdh * 2545 * 100 * 100, 3960 * diesel * 129500 * 35)
            cost_hr = diesel * dprice
        cost_af = u.div_he(cost_hr * 325851, gpm * 60)
        return {"task_id": tid, "status": "valid", "whp_hp_x1000": whp_milli,
                "pump_eff_pct": eff, "cost_cents_per_af": cost_af,
                "energy_cost_cents_hr": cost_hr, "meets_ne_65": 1 if eff >= 65 else 0}

    def render_irrig_sar(tid, d, u):
        import math
        ca = u.int_in(d["ca_meq"], 0, 400)
        mg = u.int_in(d["mg_meq"], 0, 400)
        na = u.int_in(d["na_meq"], 0, 1000)
        ecw = u.int_in(d["ecw_centi"], 1, 1000)
        ece = u.int_in(d["ece_centi"], 1, 4000)
        if ca is None or mg is None or na is None or ecw is None or ece is None:
            return u.inv(tid, "bad_value")
        cm = ca + mg
        if cm == 0:
            return u.inv(tid, "ca_mg_zero")
        denom = 5 * ece - ecw
        if denom <= 0:
            return u.inv(tid, "ec_order")
        v = u.div_he(20000 * na * na, cm)
        sar_x100 = math.isqrt(v)
        lf_pct = u.div_he(ecw * 100, denom)
        return {"task_id": tid, "status": "valid", "sar_x100": sar_x100,
                "leaching_frac_pct": lf_pct}

    RENDER_FNS = {
        "mfg-hydrocooler-78-cooling-btu": render_hydrocooler,
        "mfg-hydroponic-ab-stock-ec-ppm": render_hydro_ab,
        "mfg-invasive-herbicide-polygon-log": render_invasive,
        "mfg-irrig-pump-wire-to-water-eff": render_irrig_pump,
        "mfg-irrigation-sar-leaching-frac": render_irrig_sar,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_isco(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("area_ft2", "thickness_ft", "porosity_pct", "pce_kg", "tce_kg", "soil_tons", "nod_g_per_kg", "solution_pct")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        a = u.int_in(d.get("area_ft2"), 1, 100000000)
        th = u.int_in(d.get("thickness_ft"), 1, 10000)
        por = u.int_in(d.get("porosity_pct"), 1, 100)
        pce = u.int_in(d.get("pce_kg"), 0, 100000000)
        tce = u.int_in(d.get("tce_kg"), 0, 100000000)
        soil = u.int_in(d.get("soil_tons"), 0, 1000000000)
        nod = u.int_in(d.get("nod_g_per_kg"), 0, 100000)
        sol = u.int_in(d.get("solution_pct"), 1, 100)
        if None in (a, th, por, pce, tce, soil, nod, sol):
            return u.inv(tid, "bad_input")
        pore_ft3 = u.div_he(a * th * por, 100)
        pore_gal = u.div_he(pore_ft3 * 748052, 100000)
        stoich_kg = u.div_he(pce * 381 + tce * 258, 100)
        nod_kg = u.div_he(soil * nod * 907185, 1000000)
        total_kg = stoich_kg + nod_kg
        sol_kg = u.div_he(total_kg * 100, sol)
        sol_gal = u.div_he(sol_kg * 264172, 1000000)
        return {
            "task_id": tid, "status": "valid", "pore_ft3": pore_ft3,
            "pore_gal": pore_gal, "stoich_kmno4_kg": stoich_kg, "nod_kg": nod_kg,
            "total_kmno4_kg": total_kg, "solution_kg": sol_kg, "solution_gal": sol_gal,
        }

    def fn_render_jar(tid, d, u):
        target = u.int_in(d.get("target_ntu"), 0, 100000)
        raw_uv = u.int_in(d.get("raw_uv"), 1, 1000000)
        min_rem = u.int_in(d.get("min_removal_pct"), 0, 100)
        flow = u.int_in(d.get("flow_mgd"), 1, 10000)
        liq = u.int_in(d.get("liquid_pct"), 1, 100)
        if None in (target, raw_uv, min_rem, flow, liq):
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("jar_csv") is not None:
            raw = d.get("jar_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("dose", "ntu", "uv"), max_rows=50)
            if not isinstance(parsed, list) or len(parsed) < 1:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_input")
                if not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_input")
                dose = u.csv_int(row[0], 0, 100000)
                ntu = u.csv_int(row[1], 0, 1000000)
                uv = u.csv_int(row[2], 0, 1000000)
                if None in (dose, ntu, uv):
                    return u.inv(tid, "bad_input")
                rows.append((dose, ntu, uv))
        else:
            jars = d.get("jars")
            if not isinstance(jars, list) or len(jars) < 1 or len(jars) > 50:
                return u.inv(tid, "bad_input")
            for item in jars:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                dose = u.int_in(item.get("dose"), 0, 100000)
                ntu = u.int_in(item.get("ntu"), 0, 1000000)
                uv = u.int_in(item.get("uv"), 0, 1000000)
                if None in (dose, ntu, uv):
                    return u.inv(tid, "bad_input")
                rows.append((dose, ntu, uv))
        best = None
        for dose, ntu, uv in rows:
            rem = u.div_he((raw_uv - uv) * 100, raw_uv)
            if ntu <= target and rem >= min_rem:
                if best is None or dose < best[0]:
                    best = (dose, ntu, rem)
        if best is None:
            return u.inv(tid, "bad_input")
        dry = u.div_he(best[0] * flow * 834, 100)
        liquid = u.div_he(dry * 100, liq)
        return {
            "task_id": tid, "status": "valid", "selected_dose_mg_l": best[0],
            "selected_ntu": best[1], "uv_removal_pct": best[2],
            "dry_lb_day": dry, "liquid_lb_day": liquid, "jars_tested": len(rows),
        }

    def fn_render_edd(tid, d, u):
        limit = u.int_in(d.get("hold_days_limit"), 0, 3650)
        if limit is None:
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("edd_csv") is not None:
            raw = d.get("edd_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("t", "v", "s", "sd", "ad"), max_rows=50)
            if not isinstance(parsed, list) or len(parsed) < 1:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                if not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_input")
                t = row[0]
                if t not in ("S", "B", "M", "D", "L"):
                    return u.inv(tid, "bad_input")
                v = u.csv_int(row[1], 0, 100000000)
                s = u.csv_int(row[2], 0, 100000000)
                sd = u.parse_date(row[3])
                ad = u.parse_date(row[4])
                if v is None or s is None or sd is None or ad is None:
                    return u.inv(tid, "bad_input")
                rows.append((t, v, s, sd, ad))
        else:
            edd_rows = d.get("edd_rows")
            if not isinstance(edd_rows, list) or len(edd_rows) < 1 or len(edd_rows) > 50:
                return u.inv(tid, "bad_input")
            for item in edd_rows:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                t = item.get("t")
                if not isinstance(t, str) or t not in ("S", "B", "M", "D", "L"):
                    return u.inv(tid, "bad_input")
                v = u.int_in(item.get("v"), 0, 100000000)
                s = u.int_in(item.get("s"), 0, 100000000)
                sd_raw = item.get("sd")
                ad_raw = item.get("ad")
                if not isinstance(sd_raw, str) or not isinstance(ad_raw, str):
                    return u.inv(tid, "bad_input")
                sd = u.parse_date(sd_raw)
                ad = u.parse_date(ad_raw)
                if v is None or s is None or sd is None or ad is None:
                    return u.inv(tid, "bad_input")
                rows.append((t, v, s, sd, ad))
        sample = None
        blank_val = 0
        ms = None
        msd = None
        for t, v, s, sd, ad in rows:
            if t == "S":
                sample = (v, sd, ad)
            elif t == "B":
                blank_val = v
            elif t == "M":
                ms = (v, s)
            elif t == "D":
                msd = (v, s)
        if sample is None or ms is None or msd is None or ms[1] <= 0 or msd[1] <= 0:
            return u.inv(tid, "bad_input")
        expired = (sample[2] - sample[1]).days > limit
        blank_hit = blank_val > 0 and sample[0] > blank_val
        if expired:
            sample_flag = "R"
        elif blank_hit:
            sample_flag = "J"
        elif sample[0] == 0:
            sample_flag = "U"
        else:
            sample_flag = "OK"
        ms_rec = u.div_he(ms[0] * 100, ms[1])
        msd_rec = u.div_he(msd[0] * 100, msd[1])
        if ms_rec + msd_rec <= 0:
            return u.inv(tid, "bad_input")
        rpd = u.div_he(abs(ms_rec - msd_rec) * 200, ms_rec + msd_rec)
        if ms_rec < 50 or ms_rec > 150 or msd_rec < 50 or msd_rec > 150 or rpd > 30:
            qa_flag = "R"
        else:
            qa_flag = "OK"
        return {
            "task_id": tid, "status": "valid", "sample_flag": sample_flag,
            "qa_flag": qa_flag, "ms_recovery_pct": ms_rec,
            "msd_recovery_pct": msd_rec, "rpd_pct": rpd,
            "blank_hit": blank_hit, "expired": expired,
        }

    def fn_render_air(tid, d, u):
        waste = u.int_in(d.get("waste_tons"), 1, 1000000000)
        void = u.int_in(d.get("void_cy"), 1, 1000000000)
        cover = u.int_in(d.get("cover_soil_cy"), 0, 1000000000)
        annual = u.int_in(d.get("annual_tons"), 1, 1000000000)
        rem = u.int_in(d.get("remaining_airspace_cy"), 1, 1000000000)
        if None in (waste, void, cover, annual, rem):
            return u.inv(tid, "bad_input")
        waste_void = void - cover
        if waste_void <= 0:
            return u.inv(tid, "bad_input")
        density = u.div_he(waste * 2000, waste_void)
        cover_ratio = u.div_he(cover * 100, waste_void)
        annual_void = u.div_he(annual * waste_void, waste)
        if annual_void <= 0:
            return u.inv(tid, "bad_input")
        years = u.div_he(rem, annual_void)
        years_x10 = u.div_he(rem * 10, annual_void)
        return {
            "task_id": tid, "status": "valid", "waste_void_cy": waste_void,
            "density_lb_yd3": density, "cover_ratio_pct": cover_ratio,
            "remaining_years": years, "remaining_years_x10": years_x10,
        }

    def fn_render_gas(tid, d, u):
        nmoc = u.int_in(d.get("nmoc_ppm"), 1, 100000)
        flow = u.int_in(d.get("gas_flow_scfm"), 1, 1000000)
        flare = u.int_in(d.get("flare_scfm"), 1, 1000000)
        if None in (nmoc, flow, flare):
            return u.inv(tid, "bad_input")
        wells = []
        if d.get("well_csv") is not None:
            raw = d.get("well_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("o2", "temp", "ch4"), max_rows=50)
            if not isinstance(parsed, list) or len(parsed) < 1:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_input")
                if not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_input")
                o2 = u.csv_int(row[0], 0, 100)
                temp = u.csv_int(row[1], 0, 500)
                ch4 = u.csv_int(row[2], 0, 100)
                if None in (o2, temp, ch4):
                    return u.inv(tid, "bad_input")
                wells.append((o2, temp, ch4))
        else:
            well_list = d.get("wells")
            if not isinstance(well_list, list) or len(well_list) < 1 or len(well_list) > 50:
                return u.inv(tid, "bad_input")
            for item in well_list:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                o2 = u.int_in(item.get("o2"), 0, 100)
                temp = u.int_in(item.get("temp"), 0, 500)
                ch4 = u.int_in(item.get("ch4"), 0, 100)
                if None in (o2, temp, ch4):
                    return u.inv(tid, "bad_input")
                wells.append((o2, temp, ch4))
        max_o2 = 0
        max_temp = 0
        max_ch4 = 0
        wellhead_ok = True
        for o2, temp, ch4 in wells:
            if o2 > max_o2:
                max_o2 = o2
            if temp > max_temp:
                max_temp = temp
            if ch4 > max_ch4:
                max_ch4 = ch4
            if o2 >= 5 or temp >= 131:
                wellhead_ok = False
        nmoc_mg_yr = u.div_he(flow * nmoc * 34, 100000)
        monthly_gas_mmcf = u.div_he(flow * 60 * 24 * 30, 1000000)
        return {
            "task_id": tid, "status": "valid", "wellhead_ok": wellhead_ok,
            "max_o2_pct": max_o2, "max_temp_f": max_temp, "max_ch4_pct": max_ch4,
            "nmoc_mg_yr": nmoc_mg_yr, "www_threshold_met": nmoc_mg_yr >= 34,
            "xxx_threshold_met": nmoc_mg_yr >= 50,
            "monthly_gas_mmcf": monthly_gas_mmcf, "flare_balance_ok": flow <= flare,
        }

    RENDER_FNS = {
        "mfg-isco-oxidant-stoich-dose": fn_render_isco,
        "mfg-jar-test-alum-coagulant-opt": fn_render_jar,
        "mfg-lab-edv-ms-msd-rpd-holdtime": fn_render_edd,
        "mfg-landfill-airspace-compaction": fn_render_air,
        "mfg-landfill-gas-nmoc-tier2-qa": fn_render_gas,
    }
    return RENDER_FNS


def _init_b3():
    T1 = "mfg-layer-flock-henday-packout"

    T2 = "mfg-ldar-method21-leak-repair"

    T3 = "mfg-livestock-trailer-tqa-density"

    T4 = "mfg-logging-bmp-waterbar-culvert"

    T5 = "mfg-maple-sugarbush-tap-brix86"

    def fn_render_layer(tid, d, u):
        hc = d.get("rows_csv") is not None
        hens = u.int_in(d.get("hens"), 1, 10_000_000)
        cum = u.int_in(d.get("cum_eggs"), 0, 10_000_000_000)
        if hens is None or cum is None:
            return u.inv(tid, "invalid")
        hdr = ("grade_a", "grade_b", "checks", "feed_lbs")
        rows = []
        if hc:
            raw = u.parse_csv(d.get("rows_csv"), hdr, max_rows=50)
            if raw is None:
                return u.inv(tid, "invalid")
            for r in raw:
                if not isinstance(r, list) or len(r) != 4 or not all(isinstance(c, str) for c in r):
                    return u.inv(tid, "invalid")
                vals = [u.csv_int(c, 0, 100_000_000) for c in r]
                if any(x is None for x in vals):
                    return u.inv(tid, "invalid")
                rows.append(vals)
        else:
            arr = d.get("rows")
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
                return u.inv(tid, "invalid")
            for r in arr:
                if not isinstance(r, dict):
                    return u.inv(tid, "invalid")
                vals = [u.int_in(r.get(k), 0, 100_000_000) for k in hdr]
                if any(x is None for x in vals):
                    return u.inv(tid, "invalid")
                rows.append(vals)
        if not rows:
            return u.inv(tid, "invalid")
        ga = sum(r[0] for r in rows)
        gb = sum(r[1] for r in rows)
        ck = sum(r[2] for r in rows)
        fd = sum(r[3] for r in rows)
        total = ga + gb + ck
        if total <= 0 or cum < total:
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "eggs_total": total,
            "grade_a": ga, "grade_b": gb, "checks": ck, "feed_lbs": fd,
            "hen_day_pct_x100": u.div_he(total * 10000, hens),
            "hen_housed_cum_eggs_x100": u.div_he(cum * 100, hens),
            "feed_lbs_per_dozen_x100": u.div_he(fd * 1200, total),
            "fcr_x100": u.div_he(fd * 100, total), "grade_conserved": True,
        }

    def fn_render_ldar(tid, d, u):
        hc = d.get("rows_csv") is not None
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "invalid")
        hdr = ("component_id", "kind", "ppm", "inspected_on", "first_attempt_on", "final_repair_on")
        rows = []
        if hc:
            raw = u.parse_csv(d.get("rows_csv"), hdr, max_rows=50)
            if raw is None:
                return u.inv(tid, "invalid")
            for r in raw:
                if not isinstance(r, list) or len(r) != 6 or not all(isinstance(c, str) for c in r):
                    return u.inv(tid, "invalid")
                rows.append(r)
        else:
            arr = d.get("rows")
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
                return u.inv(tid, "invalid")
            for r in arr:
                if not isinstance(r, dict):
                    return u.inv(tid, "invalid")
                rows.append([r.get(k, "") for k in hdr])
        if not rows:
            return u.inv(tid, "invalid")
        total = leaks = vl = fl = fa_over = fin_over = open_l = dor = rep15 = 0
        for r in rows:
            cid = u.str_id(r[0])
            kind = r[1]
            if cid is None or cid == "" or kind not in ("valve", "flange"):
                return u.inv(tid, "invalid")
            ppm = u.csv_int(r[2], 0, 1_000_000) if hc else u.int_in(r[2], 0, 1_000_000)
            if ppm is None:
                return u.inv(tid, "invalid")
            insp = u.parse_date(r[3])
            if insp is None or insp > as_of:
                return u.inv(tid, "invalid")
            fa = None
            if isinstance(r[4], str) and r[4] != "":
                fa = u.parse_date(r[4])
                if fa is None or fa < insp:
                    return u.inv(tid, "invalid")
            elif r[4] not in (None, ""):
                return u.inv(tid, "invalid")
            fin = None
            if isinstance(r[5], str) and r[5] != "":
                fin = u.parse_date(r[5])
                if fin is None or fin < insp:
                    return u.inv(tid, "invalid")
            elif r[5] not in (None, ""):
                return u.inv(tid, "invalid")
            total += 1
            thr = 500 if kind == "valve" else 10000
            if ppm >= thr:
                leaks += 1
                if kind == "valve":
                    vl += 1
                else:
                    fl += 1
                elapsed = (as_of - insp).days
                fin_days = (fin - insp).days if fin is not None else None
                if fin_days is None or fin_days > 5:
                    if fa is None:
                        if elapsed > 5:
                            fa_over += 1
                    elif (fa - insp).days > 5:
                        fa_over += 1
                if fin is None:
                    open_l += 1
                    if elapsed > 15:
                        fin_over += 1
                        dor += 1
                elif (fin - insp).days > 15:
                    fin_over += 1
                else:
                    rep15 += 1
        return {
            "task_id": tid, "status": "valid", "components": total, "leaks": leaks,
            "valve_leaks": vl, "flange_leaks": fl,
            "first_attempt_overdue": fa_over, "final_repair_overdue": fin_over,
            "open_leaks": open_l, "dor_backlog": dor, "repaired_within_15d": rep15,
            "qa_ok": fa_over == 0 and fin_over == 0,
        }

    def fn_render_trailer(tid, d, u):
        deck = u.int_in(d.get("deck_sqft"), 1, 10_000_000)
        head = u.int_in(d.get("head_count"), 1, 1_000_000)
        wt = u.int_in(d.get("avg_weight_lb"), 1, 5000)
        tf = u.int_in(d.get("temp_f"), -40, 140)
        rh = u.int_in(d.get("humidity_pct"), 0, 100)
        if deck is None or head is None or wt is None or tf is None or rh is None:
            return u.inv(tid, "invalid")
        if wt < 400:
            wc, min_sqft = 0, 6
        elif wt < 700:
            wc, min_sqft = 1, 8
        elif wt < 1000:
            wc, min_sqft = 2, 10
        else:
            wc, min_sqft = 3, 12
        thi10 = u.div_he(10000 * tf - 55 * (100 - rh) * (tf - 58), 1000)
        if thi10 >= 900:
            heat = 3
        elif thi10 >= 780:
            heat = 2
        elif thi10 >= 720:
            heat = 1
        else:
            heat = 0
        return {
            "task_id": tid, "status": "valid",
            "sqft_per_head_x100": u.div_he(deck * 100, head),
            "weight_class": wc, "min_sqft_per_head": min_sqft,
            "density_ok": deck >= min_sqft * head,
            "thi_x10": thi10, "heat_status": heat,
            "danger": heat >= 2, "emergency": heat == 3, "board_ok": heat < 2,
        }

    def fn_render_logging(tid, d, u):
        hc = d.get("crossings_csv") is not None
        slope = u.int_in(d.get("slope_pct"), 0, 100)
        if slope is None:
            return u.inv(tid, "invalid")
        hdr = ("crossing_id", "drainage_acres", "rain_in_100")
        rows = []
        if hc:
            raw = u.parse_csv(d.get("crossings_csv"), hdr, max_rows=50)
            if raw is None:
                return u.inv(tid, "invalid")
            for r in raw:
                if not isinstance(r, list) or len(r) != 3 or not all(isinstance(c, str) for c in r):
                    return u.inv(tid, "invalid")
                rows.append(r)
        else:
            arr = d.get("crossings")
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
                return u.inv(tid, "invalid")
            for r in arr:
                if not isinstance(r, dict):
                    return u.inv(tid, "invalid")
                rows.append([r.get(k, "") for k in hdr])
        if not rows:
            return u.inv(tid, "invalid")
        if slope <= 5:
            interval = 100
        elif slope <= 10:
            interval = 75
        elif slope <= 15:
            interval = 50
        elif slope <= 20:
            interval = 40
        elif slope <= 25:
            interval = 30
        else:
            interval = 20
        tot_q = max_d = sum_d = 0
        for r in rows:
            cid = u.str_id(r[0])
            if cid is None or cid == "":
                return u.inv(tid, "invalid")
            if hc:
                ac = u.csv_int(r[1], 1, 100_000)
                rain = u.csv_int(r[2], 1, 10_000)
            else:
                ac = u.int_in(r[1], 1, 100_000)
                rain = u.int_in(r[2], 1, 10_000)
            if ac is None or rain is None:
                return u.inv(tid, "invalid")
            q = u.div_he(35 * rain * ac, 100)
            tot_q += q
            if q <= 100:
                dia = 12
            elif q <= 300:
                dia = 18
            elif q <= 600:
                dia = 24
            elif q <= 1200:
                dia = 30
            elif q <= 2500:
                dia = 36
            elif q <= 5000:
                dia = 48
            else:
                dia = 60
            if dia > max_d:
                max_d = dia
            sum_d += dia
        return {
            "task_id": tid, "status": "valid", "slope_pct": slope,
            "waterbar_interval_ft": interval, "crossing_count": len(rows),
            "total_q10_cfs_x100": tot_q, "max_culvert_in": max_d,
            "total_culvert_in": sum_d, "bmp_ok": slope <= 25,
        }

    def fn_render_maple(tid, d, u):
        hc = d.get("trees_csv") is not None
        sap = u.int_in(d.get("sap_gal"), 1, 1_000_000_000)
        brix = u.int_in(d.get("brix"), 1, 100)
        if sap is None or brix is None:
            return u.inv(tid, "invalid")
        hdr = ("dbh_in", "taps")
        rows = []
        if hc:
            raw = u.parse_csv(d.get("trees_csv"), hdr, max_rows=50)
            if raw is None:
                return u.inv(tid, "invalid")
            for r in raw:
                if not isinstance(r, list) or len(r) != 2 or not all(isinstance(c, str) for c in r):
                    return u.inv(tid, "invalid")
                rows.append(r)
        else:
            arr = d.get("trees")
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
                return u.inv(tid, "invalid")
            for r in arr:
                if not isinstance(r, dict):
                    return u.inv(tid, "invalid")
                rows.append([r.get(k, "") for k in hdr])
        if not rows:
            return u.inv(tid, "invalid")
        legal = planned = over = 0
        for r in rows:
            if hc:
                dbh = u.csv_int(r[0], 1, 200)
                taps = u.csv_int(r[1], 0, 10)
            else:
                dbh = u.int_in(r[0], 1, 200)
                taps = u.int_in(r[1], 0, 10)
            if dbh is None or taps is None:
                return u.inv(tid, "invalid")
            if 10 <= dbh <= 17:
                cap = 1
            elif dbh >= 18:
                cap = 2
            else:
                cap = 0
            legal += cap
            planned += taps
            if taps > cap:
                over += 1
        return {
            "task_id": tid, "status": "valid", "tree_count": len(rows),
            "legal_taps": legal, "planned_taps": planned,
            "over_tapped_trees": over, "taps_ok": over == 0,
            "syrup_gal_x100": u.div_he(sap * brix * 100, 86),
            "sap_per_syrup_x100": u.div_he(86 * 100, brix),
        }

    RENDER_FNS = {
        T1: fn_render_layer, T2: fn_render_ldar, T3: fn_render_trailer,
        T4: fn_render_logging, T5: fn_render_maple,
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
