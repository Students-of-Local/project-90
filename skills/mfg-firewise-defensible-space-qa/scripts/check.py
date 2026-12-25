#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-firewise-defensible-space-qa."""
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
    def check_firewise(tid, d, u):
        pid = u.str_id(d.get("parcel_id"), 80)
        slope = u.int_in(d.get("slope_pct"), 0, 100)
        z0, z1, z2 = d.get("zone0_ok"), d.get("zone1_ok"), d.get("zone2_ok")
        if pid is None or slope is None or not all(type(z) is bool for z in (z0, z1, z2)):
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("trees_csv") is not None:
            raw = d.get("trees_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("crown_ft", "spacing_ft", "ladder"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 3 or not all(type(x) is str for x in r):
                    return u.inv(tid, "bad_input")
                c, s, l = u.csv_int(r[0], 1, 500), u.csv_int(r[1], 0, 500), u.csv_bool(r[2])
                if c is None or s is None or l is None:
                    return u.inv(tid, "bad_input")
                rows.append((s, l))
        else:
            trees = d.get("trees")
            if not isinstance(trees, (list, tuple)) or not (1 <= len(trees) <= 50):
                return u.inv(tid, "bad_input")
            for r in trees:
                if type(r) is not dict:
                    return u.inv(tid, "bad_input")
                c = u.int_in(r.get("crown_ft"), 1, 500)
                s = u.int_in(r.get("spacing_ft"), 0, 500)
                l = r.get("ladder")
                if c is None or s is None or type(l) is not bool:
                    return u.inv(tid, "bad_input")
                rows.append((s, l))
        req = 10 if slope <= 20 else (20 if slope <= 40 else 30)
        spacing_ok = all(s >= req for s, _ in rows)
        ladder_ok = all(not l for _, l in rows)
        zone_ok = z0 and z1 and z2
        return {
            "task_id": tid,
            "status": "valid",
            "required_sep_ft": req,
            "tree_count": len(rows),
            "spacing_ok": spacing_ok,
            "ladder_ok": ladder_ok,
            "zone_ok": zone_ok,
            "compliant": spacing_ok and ladder_ok and zone_ok,
        }

    def check_flare(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("ch4_pct", "c2h6_pct", "comb_temp_f", "inlet_thc_ppm", "outlet_thc_ppm")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        ch4_p = u.int_in(d["ch4_pct"], 0, 100)
        c2_p = u.int_in(d["c2h6_pct"], 0, 100)
        temp_f = u.int_in(d["comb_temp_f"], 500, 4000)
        in_ppm = u.int_in(d["inlet_thc_ppm"], 1, 1000000)
        out_ppm = u.int_in(d["outlet_thc_ppm"], 0, 1000000)
        dre_min = 98 if d.get("dre_limit_pct") is None else u.int_in(d["dre_limit_pct"], 95, 100)
        if any(v is None for v in (ch4_p, c2_p, temp_f, in_ppm, out_ppm, dre_min)):
            return u.inv(tid, "bad_input")
        if ch4_p + c2_p > 100 or out_ppm > in_ppm:
            return u.inv(tid, "bad_input")
        nhvcz = u.div_he(1010 * ch4_p + 1760 * c2_p, 100)
        dre_val = u.div_he(100 * (in_ppm - out_ppm), in_ppm)
        ok_nhv, ok_temp, ok_dre = nhvcz >= 270, temp_f >= 1500, dre_val >= dre_min
        return {
            "task_id": tid,
            "status": "valid",
            "nhvcz_btu_scf": nhvcz,
            "dre_pct": dre_val,
            "dre_limit_pct": dre_min,
            "nhv_ok": ok_nhv,
            "temp_ok": ok_temp,
            "dre_ok": ok_dre,
            "compliant": ok_nhv and ok_temp and ok_dre,
        }

    def check_depack(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("load_id", "gross_lbs", "contamination_lbs", "reject_threshold_pct", "tip_rate_cents_per_ton", "surcharge_cents")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        load_id = u.str_id(d["load_id"], 80)
        gross_lb = u.int_in(d["gross_lbs"], 1, 200000)
        cont_lb = u.int_in(d["contamination_lbs"], 0, 200000)
        max_pct = u.int_in(d["reject_threshold_pct"], 0, 100)
        tip_rate = u.int_in(d["tip_rate_cents_per_ton"], 0, 1000000)
        surcharge = u.int_in(d["surcharge_cents"], 0, 1000000)
        if any(v is None for v in (load_id, gross_lb, cont_lb, max_pct, tip_rate, surcharge)) or cont_lb > gross_lb:
            return u.inv(tid, "bad_input")
        cpct = u.div_he(100 * cont_lb, gross_lb)
        is_acc = cpct <= max_pct
        applied_sur = 0 if is_acc else surcharge
        return {
            "task_id": tid,
            "status": "valid",
            "contam_pct": cpct,
            "accepted": is_acc,
            "slurry_centitons": u.div_he(100 * (gross_lb - cont_lb), 2000),
            "residue_centitons": u.div_he(100 * cont_lb, 2000),
            "surcharge_applied_cents": applied_sur,
            "total_tip_cents": u.div_he(gross_lb * tip_rate, 2000) + applied_sur,
        }

    def check_forest(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("plot_id", "dbh_in", "species_group", "trees", "buffer_pct")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        plot = u.str_id(d["plot_id"], 80)
        diam = u.int_in(d["dbh_in"], 1, 120)
        grp = d["species_group"]
        tree_cnt = u.int_in(d["trees"], 1, 100000)
        buf_p = u.int_in(d["buffer_pct"], 0, 40)
        table = {"pine": (11, 40), "oak": (16, 50), "mixed": (13, 45), "fir": (10, 35)}
        if any(v is None for v in (plot, diam, tree_cnt, buf_p)) or type(grp) is not str or grp not in table:
            return u.inv(tid, "bad_input")
        c2, c1 = table[grp]
        per_kg = u.div_he(diam * (c2 * diam + c1), 10)
        tot_kg = per_kg * tree_cnt
        carb_kg = u.div_he(tot_kg, 2)
        co2_kg = u.div_he(carb_kg * 3667, 1000)
        buf_kg = u.div_he(co2_kg * buf_p, 100)
        net_kg = co2_kg - buf_kg
        return {
            "task_id": tid,
            "status": "valid",
            "per_tree_biomass_kg": per_kg,
            "total_biomass_kg": tot_kg,
            "carbon_kg": carb_kg,
            "co2e_kg": co2_kg,
            "buffer_deduction_kg": buf_kg,
            "net_co2e_kg": net_kg,
            "tco2e_centi": u.div_he(net_kg * 100, 1000),
        }

    def check_ecoli(tid, d, u):
        site = u.str_id(d["site_id"], 80)
        die_days = u.int_in(d["dieoff_days"], 0, 60)
        if site is None or die_days is None:
            return u.inv(tid, "bad_input")
        readings = []
        if d.get("samples_csv") is not None:
            blob = d["samples_csv"]
            if type(blob) is not str:
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(blob, ("ecoli",), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 1 or type(row[0]) is not str:
                    return u.inv(tid, "bad_input")
                val = u.csv_int(row[0], 1, 1000000)
                if val is None:
                    return u.inv(tid, "bad_input")
                readings.append(val)
        else:
            raw_list = d["samples"]
            if not isinstance(raw_list, (list, tuple)) or not (1 <= len(raw_list) <= 50):
                return u.inv(tid, "bad_input")
            for item in raw_list:
                val = u.int_in(item, 1, 1000000)
                if val is None:
                    return u.inv(tid, "bad_input")
                readings.append(val)
        cnt = len(readings)
        ordered = sorted(readings)
        product = 1
        for x in ordered:
            product *= x
        left, right = 0, ordered[-1]
        while left < right:
            m = (left + right + 1) >> 1
            if m ** cnt <= product:
                left = m
            else:
                right = m - 1
        gm_val = left
        stv_idx = min(cnt, max(1, (9 * cnt + 9) // 10)) - 1
        stv_val = ordered[stv_idx]
        cur = gm_val
        needed_days = 0
        while cur > 126 and needed_days < 120:
            cur = u.div_he(cur * 1000, 3162)
            needed_days += 1
        after_die = gm_val
        for _ in range(die_days):
            after_die = u.div_he(after_die * 1000, 3162)
        ok_gm = gm_val <= 126
        ok_stv = stv_val <= 410
        return {
            "task_id": tid,
            "status": "valid",
            "sample_count": cnt,
            "gm_cfu": gm_val,
            "stv_cfu": stv_val,
            "gm_ok": ok_gm,
            "stv_ok": ok_stv,
            "dieoff_required_days": needed_days,
            "effective_gm_cfu": after_die,
            "dieoff_ok": after_die <= 126,
            "compliant": ok_gm and ok_stv,
        }

    CHECK_FNS = {
        "mfg-firewise-defensible-space-qa": check_firewise,
        "mfg-flare-thermal-ox-dre-nhv": check_flare,
        "mfg-foodwaste-depack-tipfee-tie": check_depack,
        "mfg-forest-carbon-allometric-tco2": check_forest,
        "mfg-fsma-ag-water-ecoli-gm-stv": check_ecoli,
    }
    return CHECK_FNS


def _init_b1():
    def check_hydrocooler(tid, d, u):
        bounds = (
            ("lbs_hr", 1, 200000),
            ("field_temp_f", 32, 130),
            ("target_temp_f", 32, 80),
            ("resp_btu_ton_hr", 0, 20000),
        )
        v = {}
        for k, lo_b, hi_b in bounds:
            val = u.int_in(d[k], lo_b, hi_b)
            if val is None:
                return u.inv(tid, "bad_value")
            v[k] = val
        if v["target_temp_f"] > v["field_temp_f"]:
            return u.inv(tid, "temp_order")
        dt_f = v["field_temp_f"] - v["target_temp_f"]
        sens = u.div_he(v["lbs_hr"] * 85 * dt_f, 100)
        resp_btu = u.div_he(v["lbs_hr"] * v["resp_btu_ton_hr"], 2000)
        tot_btu = sens + resp_btu
        return {
            "task_id": tid,
            "status": "valid",
            "sensible_btu_hr": sens,
            "respiration_btu_hr": resp_btu,
            "total_btu_hr": tot_btu,
            "cooling_tons": u.div_he(tot_btu, 12000),
            "dwell_minutes": u.div_he(7 * dt_f, 8),
        }

    def check_hydro_ab(tid, d, u):
        bounds = (
            ("n_ppm", 0, 1000), ("p_ppm", 0, 1000), ("k_ppm", 0, 2000),
            ("ca_ppm", 0, 1000), ("mg_ppm", 0, 1000), ("s_ppm", 0, 1000),
            ("alk_ppm", 0, 2000), ("tank_l", 1, 100000), ("ratio", 1, 1000),
        )
        v = {}
        for k, lo_b, hi_b in bounds:
            val = u.int_in(d[k], lo_b, hi_b)
            if val is None:
                return u.inv(tid, "bad_value")
            v[k] = val
        k_excess = v["k_ppm"] * 31 - v["p_ppm"] * 39
        if k_excess < 0:
            return u.inv(tid, "k_low")
        stock_vol = v["tank_l"] * v["ratio"]
        ca_wt = u.div_he(v["ca_ppm"] * stock_vol * 164, 40000)
        kno3_wt = u.div_he(k_excess * stock_vol * 101, 1209000)
        mkp_wt = u.div_he(v["p_ppm"] * stock_vol * 136, 31000)
        mg_wt = u.div_he(v["mg_ppm"] * stock_vol * 120, 24000)
        s_from_mg = u.div_he(v["mg_ppm"] * 4, 3)
        return {
            "task_id": tid,
            "status": "valid",
            "ca_no3_g": ca_wt,
            "kno3_g": kno3_wt,
            "kh2po4_g": mkp_wt,
            "mgso4_g": mg_wt,
            "tank_a_g": ca_wt,
            "tank_b_g": kno3_wt + mkp_wt + mg_wt,
            "bicarb_ppm": u.div_he(v["alk_ppm"] * 61, 50),
            "s_supplied_ppm": s_from_mg,
            "s_gap_ppm": v["s_ppm"] - s_from_mg,
        }

    def check_invasive(tid, d, u):
        raw_polys = d["polys"]
        if type(raw_polys) is not list or not (1 <= len(raw_polys) <= 50):
            return u.inv(tid, "bad_polys")
        by_pair = {}
        tot_ac = 0
        for poly in raw_polys:
            if type(poly) is not dict or set(poly.keys()) != {"sp", "me", "ac"}:
                return u.inv(tid, "bad_polys")
            sp_v = u.str_id(poly["sp"], 40)
            me_v = u.str_id(poly["me"], 40)
            ac_v = u.int_in(poly["ac"], 1, 1000000)
            if sp_v is None or me_v is None or ac_v is None:
                return u.inv(tid, "bad_polys")
            by_pair[(sp_v, me_v)] = by_pair.get((sp_v, me_v), 0) + ac_v
            tot_ac += ac_v
        mix = u.int_in(d["mix_oz"], 0, 1000000)
        spray = u.int_in(d["spray_oz"], 0, 1000000)
        bp = u.int_in(d["mix_pct_bp"], 0, 10000)
        buf_ft = u.int_in(d["buffer_ft"], 0, 10000)
        is_aq = u.int_in(d["aquatic"], 0, 1)
        if any(x is None for x in (mix, spray, bp, buf_ft, is_aq)):
            return u.inv(tid, "bad_value")
        c_mix = u.div_he(mix * bp, 10000)
        c_spr = u.div_he(spray * bp, 10000)
        min_buf = 50 if is_aq == 1 else 100
        return {
            "task_id": tid,
            "status": "valid",
            "groups": [{"sp": sp_v, "me": me_v, "ac": by_pair[(sp_v, me_v)]} for sp_v, me_v in sorted(by_pair)],
            "total_acres_milli": tot_ac,
            "tank_delta_oz": mix - spray,
            "conc_mixed_oz": c_mix,
            "conc_sprayed_oz": c_spr,
            "conc_delta_oz": c_mix - c_spr,
            "required_buffer_ft": min_buf,
            "buffer_ok": int(buf_ft >= min_buf),
            "reconciled": int(mix == spray),
        }

    def check_irrig_pump(tid, d, u):
        bounds = (
            ("gpm", 1, 50000), ("tdh_ft", 1, 1000), ("kwh_hr", 0, 20000),
            ("diesel_gph", 0, 2000), ("rate_cents_kwh", 1, 100), ("diesel_cents_gal", 1, 3000),
        )
        v = {}
        for k, lo_b, hi_b in bounds:
            val = u.int_in(d[k], lo_b, hi_b)
            if val is None:
                return u.inv(tid, "bad_value")
            v[k] = val
        if v["kwh_hr"] == 0 and v["diesel_gph"] == 0:
            return u.inv(tid, "no_energy")
        if v["kwh_hr"] > 0 and v["diesel_gph"] > 0:
            return u.inv(tid, "energy_conflict")
        hyd_prod = v["gpm"] * v["tdh_ft"]
        whp = u.div_he(hyd_prod * 1000, 3960)
        if v["kwh_hr"] > 0:
            eff_pct = u.div_he(hyd_prod * 254500, 3960 * v["kwh_hr"] * 3412)
            hr_cost = v["kwh_hr"] * v["rate_cents_kwh"]
        else:
            eff_pct = u.div_he(hyd_prod * 25450000, 3960 * v["diesel_gph"] * 129500 * 35)
            hr_cost = v["diesel_gph"] * v["diesel_cents_gal"]
        af_cost = u.div_he(hr_cost * 325851, v["gpm"] * 60)
        return {
            "task_id": tid,
            "status": "valid",
            "whp_hp_x1000": whp,
            "pump_eff_pct": eff_pct,
            "cost_cents_per_af": af_cost,
            "energy_cost_cents_hr": hr_cost,
            "meets_ne_65": int(eff_pct >= 65),
        }

    def check_irrig_sar(tid, d, u):
        import math as _m
        bounds = (
            ("ca_meq", 0, 400), ("mg_meq", 0, 400), ("na_meq", 0, 1000),
            ("ecw_centi", 1, 1000), ("ece_centi", 1, 4000),
        )
        v = {}
        for k, lo_b, hi_b in bounds:
            val = u.int_in(d[k], lo_b, hi_b)
            if val is None:
                return u.inv(tid, "bad_value")
            v[k] = val
        divalent = v["ca_meq"] + v["mg_meq"]
        if divalent == 0:
            return u.inv(tid, "ca_mg_zero")
        lf_den = 5 * v["ece_centi"] - v["ecw_centi"]
        if lf_den <= 0:
            return u.inv(tid, "ec_order")
        sar_sq = u.div_he(20000 * v["na_meq"] * v["na_meq"], divalent)
        return {
            "task_id": tid,
            "status": "valid",
            "sar_x100": _m.isqrt(sar_sq),
            "leaching_frac_pct": u.div_he(v["ecw_centi"] * 100, lf_den),
        }

    CHECK_FNS = {
        "mfg-hydrocooler-78-cooling-btu": check_hydrocooler,
        "mfg-hydroponic-ab-stock-ec-ppm": check_hydro_ab,
        "mfg-invasive-herbicide-polygon-log": check_invasive,
        "mfg-irrig-pump-wire-to-water-eff": check_irrig_pump,
        "mfg-irrigation-sar-leaching-frac": check_irrig_sar,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_isco(tid, d, u):
        specs = (
            ("area_ft2", 1, 100000000), ("thickness_ft", 1, 10000), ("porosity_pct", 1, 100),
            ("pce_kg", 0, 100000000), ("tce_kg", 0, 100000000), ("soil_tons", 0, 1000000000),
            ("nod_g_per_kg", 0, 100000), ("solution_pct", 1, 100),
        )
        vals = {}
        for k, lo, hi in specs:
            x = u.int_in(d.get(k), lo, hi)
            if x is None:
                return u.inv(tid, "bad_input")
            vals[k] = x
        pv_ft3 = u.div_he(vals["area_ft2"] * vals["thickness_ft"] * vals["porosity_pct"], 100)
        pv_gal = u.div_he(pv_ft3 * 748052, 100000)
        stoich = u.div_he(vals["pce_kg"] * 381 + vals["tce_kg"] * 258, 100)
        nod_kg = u.div_he(vals["soil_tons"] * vals["nod_g_per_kg"] * 907185, 1000000)
        total = stoich + nod_kg
        sol_kg = u.div_he(total * 100, vals["solution_pct"])
        sol_gal = u.div_he(sol_kg * 264172, 1000000)
        return {
            "task_id": tid, "status": "valid", "pore_ft3": pv_ft3,
            "pore_gal": pv_gal, "stoich_kmno4_kg": stoich, "nod_kg": nod_kg,
            "total_kmno4_kg": total, "solution_kg": sol_kg, "solution_gal": sol_gal,
        }

    def fn_check_jar(tid, d, u):
        target = u.int_in(d.get("target_ntu"), 0, 100000)
        raw_uv = u.int_in(d.get("raw_uv"), 1, 1000000)
        min_rem = u.int_in(d.get("min_removal_pct"), 0, 100)
        flow = u.int_in(d.get("flow_mgd"), 1, 10000)
        liq = u.int_in(d.get("liquid_pct"), 1, 100)
        if None in (target, raw_uv, min_rem, flow, liq):
            return u.inv(tid, "bad_input")
        parsed_rows = []
        if d.get("jar_csv") is not None:
            raw = d.get("jar_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            csv_rows = u.parse_csv(raw, ("dose", "ntu", "uv"), max_rows=50)
            if not isinstance(csv_rows, list) or not csv_rows:
                return u.inv(tid, "bad_input")
            for r in csv_rows:
                if not isinstance(r, (list, tuple)) or len(r) != 3 or not all(type(cell) is str for cell in r):
                    return u.inv(tid, "bad_input")
                dose, ntu, uv = u.csv_int(r[0], 0, 100000), u.csv_int(r[1], 0, 1000000), u.csv_int(r[2], 0, 1000000)
                if None in (dose, ntu, uv):
                    return u.inv(tid, "bad_input")
                parsed_rows.append((dose, ntu, uv))
        else:
            jars = d.get("jars")
            if type(jars) is not list or not (1 <= len(jars) <= 50):
                return u.inv(tid, "bad_input")
            for obj in jars:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_input")
                dose = u.int_in(obj.get("dose"), 0, 100000)
                ntu = u.int_in(obj.get("ntu"), 0, 1000000)
                uv = u.int_in(obj.get("uv"), 0, 1000000)
                if None in (dose, ntu, uv):
                    return u.inv(tid, "bad_input")
                parsed_rows.append((dose, ntu, uv))
        chosen = None
        for dose, ntu, uv in parsed_rows:
            removal = u.div_he((raw_uv - uv) * 100, raw_uv)
            if ntu <= target and removal >= min_rem and (chosen is None or dose < chosen[0]):
                chosen = (dose, ntu, removal)
        if chosen is None:
            return u.inv(tid, "bad_input")
        dry = u.div_he(chosen[0] * flow * 834, 100)
        liquid = u.div_he(dry * 100, liq)
        return {
            "task_id": tid, "status": "valid", "selected_dose_mg_l": chosen[0],
            "selected_ntu": chosen[1], "uv_removal_pct": chosen[2],
            "dry_lb_day": dry, "liquid_lb_day": liquid, "jars_tested": len(parsed_rows),
        }

    def fn_check_edd(tid, d, u):
        limit = u.int_in(d.get("hold_days_limit"), 0, 3650)
        if limit is None:
            return u.inv(tid, "bad_input")
        parsed_rows = []
        if d.get("edd_csv") is not None:
            raw = d.get("edd_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            csv_rows = u.parse_csv(raw, ("t", "v", "s", "sd", "ad"), max_rows=50)
            if not isinstance(csv_rows, list) or not csv_rows:
                return u.inv(tid, "bad_input")
            for r in csv_rows:
                if not isinstance(r, (list, tuple)) or len(r) != 5 or not all(type(cell) is str for cell in r):
                    return u.inv(tid, "bad_input")
                kind = r[0]
                if kind not in ("S", "B", "M", "D", "L"):
                    return u.inv(tid, "bad_input")
                val = u.csv_int(r[1], 0, 100000000)
                spike = u.csv_int(r[2], 0, 100000000)
                start = u.parse_date(r[3])
                done = u.parse_date(r[4])
                if None in (val, spike, start, done):
                    return u.inv(tid, "bad_input")
                parsed_rows.append((kind, val, spike, start, done))
        else:
            edd_rows = d.get("edd_rows")
            if type(edd_rows) is not list or not (1 <= len(edd_rows) <= 50):
                return u.inv(tid, "bad_input")
            for obj in edd_rows:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_input")
                kind = obj.get("t")
                if type(kind) is not str or kind not in ("S", "B", "M", "D", "L"):
                    return u.inv(tid, "bad_input")
                val = u.int_in(obj.get("v"), 0, 100000000)
                spike = u.int_in(obj.get("s"), 0, 100000000)
                start = u.parse_date(obj.get("sd"))
                done = u.parse_date(obj.get("ad"))
                if None in (val, spike, start, done):
                    return u.inv(tid, "bad_input")
                parsed_rows.append((kind, val, spike, start, done))
        sample = None
        blank_val = 0
        ms = None
        msd = None
        for kind, val, spike, start, done in parsed_rows:
            if kind == "S":
                sample = (val, start, done)
            elif kind == "B":
                blank_val = val
            elif kind == "M":
                ms = (val, spike)
            elif kind == "D":
                msd = (val, spike)
        if sample is None or ms is None or msd is None or ms[1] <= 0 or msd[1] <= 0:
            return u.inv(tid, "bad_input")
        expired = (sample[2] - sample[1]).days > limit
        blank_hit = blank_val > 0 and sample[0] > blank_val
        flag = "R" if expired else ("J" if blank_hit else ("U" if sample[0] == 0 else "OK"))
        ms_rec = u.div_he(ms[0] * 100, ms[1])
        msd_rec = u.div_he(msd[0] * 100, msd[1])
        if ms_rec + msd_rec <= 0:
            return u.inv(tid, "bad_input")
        rpd = u.div_he(abs(ms_rec - msd_rec) * 200, ms_rec + msd_rec)
        qa_flag = "R" if (not (50 <= ms_rec <= 150) or not (50 <= msd_rec <= 150) or rpd > 30) else "OK"
        return {
            "task_id": tid, "status": "valid", "sample_flag": flag,
            "qa_flag": qa_flag, "ms_recovery_pct": ms_rec,
            "msd_recovery_pct": msd_rec, "rpd_pct": rpd,
            "blank_hit": blank_hit, "expired": expired,
        }

    def fn_check_air(tid, d, u):
        specs = (
            ("waste_tons", 1, 1000000000), ("void_cy", 1, 1000000000),
            ("cover_soil_cy", 0, 1000000000), ("annual_tons", 1, 1000000000),
            ("remaining_airspace_cy", 1, 1000000000),
        )
        vals = {}
        for k, lo, hi in specs:
            x = u.int_in(d.get(k), lo, hi)
            if x is None:
                return u.inv(tid, "bad_input")
            vals[k] = x
        waste_void = vals["void_cy"] - vals["cover_soil_cy"]
        if waste_void <= 0:
            return u.inv(tid, "bad_input")
        density = u.div_he(vals["waste_tons"] * 2000, waste_void)
        cover_ratio = u.div_he(vals["cover_soil_cy"] * 100, waste_void)
        annual_void = u.div_he(vals["annual_tons"] * waste_void, vals["waste_tons"])
        if annual_void <= 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid", "waste_void_cy": waste_void,
            "density_lb_yd3": density, "cover_ratio_pct": cover_ratio,
            "remaining_years": u.div_he(vals["remaining_airspace_cy"], annual_void),
            "remaining_years_x10": u.div_he(vals["remaining_airspace_cy"] * 10, annual_void),
        }

    def fn_check_gas(tid, d, u):
        nmoc = u.int_in(d.get("nmoc_ppm"), 1, 100000)
        flow = u.int_in(d.get("gas_flow_scfm"), 1, 1000000)
        flare = u.int_in(d.get("flare_scfm"), 1, 1000000)
        if None in (nmoc, flow, flare):
            return u.inv(tid, "bad_input")
        well_rows = []
        if d.get("well_csv") is not None:
            raw = d.get("well_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            csv_rows = u.parse_csv(raw, ("o2", "temp", "ch4"), max_rows=50)
            if not isinstance(csv_rows, list) or not csv_rows:
                return u.inv(tid, "bad_input")
            for r in csv_rows:
                if not isinstance(r, (list, tuple)) or len(r) != 3 or not all(type(cell) is str for cell in r):
                    return u.inv(tid, "bad_input")
                o2, temp, ch4 = u.csv_int(r[0], 0, 100), u.csv_int(r[1], 0, 500), u.csv_int(r[2], 0, 100)
                if None in (o2, temp, ch4):
                    return u.inv(tid, "bad_input")
                well_rows.append((o2, temp, ch4))
        else:
            well_list = d.get("wells")
            if type(well_list) is not list or not (1 <= len(well_list) <= 50):
                return u.inv(tid, "bad_input")
            for obj in well_list:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_input")
                o2 = u.int_in(obj.get("o2"), 0, 100)
                temp = u.int_in(obj.get("temp"), 0, 500)
                ch4 = u.int_in(obj.get("ch4"), 0, 100)
                if None in (o2, temp, ch4):
                    return u.inv(tid, "bad_input")
                well_rows.append((o2, temp, ch4))
        max_o2 = max(r[0] for r in well_rows)
        max_temp = max(r[1] for r in well_rows)
        max_ch4 = max(r[2] for r in well_rows)
        wellhead_ok = all(r[0] < 5 and r[1] < 131 for r in well_rows)
        nmoc_mg_yr = u.div_he(flow * nmoc * 34, 100000)
        monthly_gas_mmcf = u.div_he(flow * 60 * 24 * 30, 1000000)
        return {
            "task_id": tid, "status": "valid", "wellhead_ok": wellhead_ok,
            "max_o2_pct": max_o2, "max_temp_f": max_temp, "max_ch4_pct": max_ch4,
            "nmoc_mg_yr": nmoc_mg_yr, "www_threshold_met": nmoc_mg_yr >= 34,
            "xxx_threshold_met": nmoc_mg_yr >= 50,
            "monthly_gas_mmcf": monthly_gas_mmcf, "flare_balance_ok": flow <= flare,
        }

    CHECK_FNS = {
        "mfg-isco-oxidant-stoich-dose": fn_check_isco,
        "mfg-jar-test-alum-coagulant-opt": fn_check_jar,
        "mfg-lab-edv-ms-msd-rpd-holdtime": fn_check_edd,
        "mfg-landfill-airspace-compaction": fn_check_air,
        "mfg-landfill-gas-nmoc-tier2-qa": fn_check_gas,
    }
    return CHECK_FNS


def _init_b3():
    T1 = "mfg-layer-flock-henday-packout"

    T2 = "mfg-ldar-method21-leak-repair"

    T3 = "mfg-livestock-trailer-tqa-density"

    T4 = "mfg-logging-bmp-waterbar-culvert"

    T5 = "mfg-maple-sugarbush-tap-brix86"

    def fn_check_layer(tid, d, u):
        csv_ok = d.get("rows_csv") is not None
        n_hens = u.int_in(d.get("hens"), 1, 10_000_000)
        n_cum = u.int_in(d.get("cum_eggs"), 0, 10_000_000_000)
        if n_hens is None or n_cum is None:
            return u.inv(tid, "invalid")
        cols = ("grade_a", "grade_b", "checks", "feed_lbs")
        records = []
        if csv_ok:
            parsed = u.parse_csv(d.get("rows_csv"), cols, max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid")
            for line in parsed:
                if not isinstance(line, list) or len(line) != 4 or not all(type(x) is str for x in line):
                    return u.inv(tid, "invalid")
                q = [u.csv_int(x, 0, 100_000_000) for x in line]
                if any(x is None for x in q):
                    return u.inv(tid, "invalid")
                records.append(q)
        else:
            got = d.get("rows")
            if type(got) is not list or not (1 <= len(got) <= 50):
                return u.inv(tid, "invalid")
            for item in got:
                if type(item) is not dict:
                    return u.inv(tid, "invalid")
                q = [u.int_in(item.get(c), 0, 100_000_000) for c in cols]
                if any(x is None for x in q):
                    return u.inv(tid, "invalid")
                records.append(q)
        a, b, c, f = (sum(x[i] for x in records) for i in range(4))
        tot = a + b + c
        if tot <= 0 or n_cum < tot:
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "eggs_total": tot,
            "grade_a": a, "grade_b": b, "checks": c, "feed_lbs": f,
            "hen_day_pct_x100": u.div_he(tot * 10000, n_hens),
            "hen_housed_cum_eggs_x100": u.div_he(n_cum * 100, n_hens),
            "feed_lbs_per_dozen_x100": u.div_he(f * 1200, tot),
            "fcr_x100": u.div_he(f * 100, tot), "grade_conserved": True,
        }

    def fn_check_ldar(tid, d, u):
        csv_ok = d.get("rows_csv") is not None
        cutoff = u.parse_date(d.get("as_of"))
        if cutoff is None:
            return u.inv(tid, "invalid")
        cols = ("component_id", "kind", "ppm", "inspected_on", "first_attempt_on", "final_repair_on")
        table = []
        if csv_ok:
            parsed = u.parse_csv(d.get("rows_csv"), cols, max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid")
            for line in parsed:
                if not isinstance(line, list) or len(line) != 6 or not all(type(x) is str for x in line):
                    return u.inv(tid, "invalid")
                table.append(line)
        else:
            got = d.get("rows")
            if type(got) is not list or not (1 <= len(got) <= 50):
                return u.inv(tid, "invalid")
            for item in got:
                if type(item) is not dict:
                    return u.inv(tid, "invalid")
                table.append([item.get(c, "") for c in cols])
        n = n_leak = n_vl = n_fl = n_fa = n_fin = n_open = n_dor = n_ok = 0
        for line in table:
            ident = u.str_id(line[0])
            k = line[1]
            if ident is None or k not in ("valve", "flange"):
                return u.inv(tid, "invalid")
            val = u.csv_int(line[2], 0, 1_000_000) if csv_ok else u.int_in(line[2], 0, 1_000_000)
            if val is None:
                return u.inv(tid, "invalid")
            date0 = u.parse_date(line[3])
            if date0 is None or date0 > cutoff:
                return u.inv(tid, "invalid")
            d1 = None
            if type(line[4]) is str and line[4] != "":
                d1 = u.parse_date(line[4])
                if d1 is None or d1 < date0:
                    return u.inv(tid, "invalid")
            elif line[4] not in (None, ""):
                return u.inv(tid, "invalid")
            d2 = None
            if type(line[5]) is str and line[5] != "":
                d2 = u.parse_date(line[5])
                if d2 is None or d2 < date0:
                    return u.inv(tid, "invalid")
            elif line[5] not in (None, ""):
                return u.inv(tid, "invalid")
            n += 1
            limit = 500 if k == "valve" else 10000
            if val >= limit:
                n_leak += 1
                if k == "valve":
                    n_vl += 1
                else:
                    n_fl += 1
                age = (cutoff - date0).days
                dd = (d2 - date0).days if d2 is not None else None
                if dd is None or dd > 5:
                    if d1 is None:
                        if age > 5:
                            n_fa += 1
                    elif (d1 - date0).days > 5:
                        n_fa += 1
                if d2 is None:
                    n_open += 1
                    if age > 15:
                        n_fin += 1
                        n_dor += 1
                elif (d2 - date0).days > 15:
                    n_fin += 1
                else:
                    n_ok += 1
        return {
            "task_id": tid, "status": "valid", "components": n, "leaks": n_leak,
            "valve_leaks": n_vl, "flange_leaks": n_fl,
            "first_attempt_overdue": n_fa, "final_repair_overdue": n_fin,
            "open_leaks": n_open, "dor_backlog": n_dor, "repaired_within_15d": n_ok,
            "qa_ok": n_fa == 0 and n_fin == 0,
        }

    def fn_check_trailer(tid, d, u):
        area = u.int_in(d.get("deck_sqft"), 1, 10_000_000)
        cnt = u.int_in(d.get("head_count"), 1, 1_000_000)
        weight = u.int_in(d.get("avg_weight_lb"), 1, 5000)
        temp = u.int_in(d.get("temp_f"), -40, 140)
        humid = u.int_in(d.get("humidity_pct"), 0, 100)
        if any(x is None for x in (area, cnt, weight, temp, humid)):
            return u.inv(tid, "invalid")
        cls, floor = 3, 12
        for lim, c_val, f_val in ((400, 0, 6), (700, 1, 8), (1000, 2, 10)):
            if weight < lim:
                cls, floor = c_val, f_val
                break
        thi_x10 = u.div_he(10000 * temp - 55 * (100 - humid) * (temp - 58), 1000)
        code = sum(1 for cut in (720, 780, 900) if thi_x10 >= cut)
        return {
            "task_id": tid, "status": "valid",
            "sqft_per_head_x100": u.div_he(area * 100, cnt),
            "weight_class": cls, "min_sqft_per_head": floor,
            "density_ok": area >= floor * cnt,
            "thi_x10": thi_x10, "heat_status": code,
            "danger": code >= 2, "emergency": code == 3, "board_ok": code < 2,
        }

    def fn_check_logging(tid, d, u):
        csv_ok = d.get("crossings_csv") is not None
        grade = u.int_in(d.get("slope_pct"), 0, 100)
        if grade is None:
            return u.inv(tid, "invalid")
        cols = ("crossing_id", "drainage_acres", "rain_in_100")
        table = []
        if csv_ok:
            parsed = u.parse_csv(d.get("crossings_csv"), cols, max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid")
            for line in parsed:
                if not isinstance(line, list) or len(line) != 3 or not all(type(x) is str for x in line):
                    return u.inv(tid, "invalid")
                table.append(line)
        else:
            got = d.get("crossings")
            if type(got) is not list or not (1 <= len(got) <= 50):
                return u.inv(tid, "invalid")
            for item in got:
                if type(item) is not dict:
                    return u.inv(tid, "invalid")
                table.append([item.get(c, "") for c in cols])
        spacing = 20
        for g_lim, iv in ((5, 100), (10, 75), (15, 50), (20, 40), (25, 30)):
            if grade <= g_lim:
                spacing = iv
                break
        q_total = biggest = dia_total = 0
        for line in table:
            ident = u.str_id(line[0])
            if ident is None:
                return u.inv(tid, "invalid")
            if csv_ok:
                acres = u.csv_int(line[1], 1, 100_000)
                rain = u.csv_int(line[2], 1, 10_000)
            else:
                acres = u.int_in(line[1], 1, 100_000)
                rain = u.int_in(line[2], 1, 10_000)
            if acres is None or rain is None:
                return u.inv(tid, "invalid")
            flow = u.div_he(35 * rain * acres, 100)
            q_total += flow
            pipe = 60
            for q_lim, p_in in ((100, 12), (300, 18), (600, 24), (1200, 30), (2500, 36), (5000, 48)):
                if flow <= q_lim:
                    pipe = p_in
                    break
            if pipe > biggest:
                biggest = pipe
            dia_total += pipe
        return {
            "task_id": tid, "status": "valid", "slope_pct": grade,
            "waterbar_interval_ft": spacing, "crossing_count": len(table),
            "total_q10_cfs_x100": q_total, "max_culvert_in": biggest,
            "total_culvert_in": dia_total, "bmp_ok": grade <= 25,
        }

    def fn_check_maple(tid, d, u):
        csv_ok = d.get("trees_csv") is not None
        gallons = u.int_in(d.get("sap_gal"), 1, 1_000_000_000)
        sugar = u.int_in(d.get("brix"), 1, 100)
        if gallons is None or sugar is None:
            return u.inv(tid, "invalid")
        cols = ("dbh_in", "taps")
        table = []
        if csv_ok:
            parsed = u.parse_csv(d.get("trees_csv"), cols, max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid")
            for line in parsed:
                if not isinstance(line, list) or len(line) != 2 or not all(type(x) is str for x in line):
                    return u.inv(tid, "invalid")
                table.append(line)
        else:
            got = d.get("trees")
            if type(got) is not list or not (1 <= len(got) <= 50):
                return u.inv(tid, "invalid")
            for item in got:
                if type(item) is not dict:
                    return u.inv(tid, "invalid")
                table.append([item.get(c, "") for c in cols])
        allowed = used = exceeded = 0
        for line in table:
            if csv_ok:
                diameter = u.csv_int(line[0], 1, 200)
                count = u.csv_int(line[1], 0, 10)
            else:
                diameter = u.int_in(line[0], 1, 200)
                count = u.int_in(line[1], 0, 10)
            if diameter is None or count is None:
                return u.inv(tid, "invalid")
            maximum = 0 if diameter < 10 else (1 if diameter <= 17 else 2)
            allowed += maximum
            used += count
            if count > maximum:
                exceeded += 1
        return {
            "task_id": tid, "status": "valid", "tree_count": len(table),
            "legal_taps": allowed, "planned_taps": used,
            "over_tapped_trees": exceeded, "taps_ok": exceeded == 0,
            "syrup_gal_x100": u.div_he(gallons * sugar * 100, 86),
            "sap_per_syrup_x100": u.div_he(86 * 100, sugar),
        }

    CHECK_FNS = {
        T1: fn_check_layer, T2: fn_check_ldar, T3: fn_check_trailer,
        T4: fn_check_logging, T5: fn_check_maple,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "WUI parcel tree crown-spacing, slope % & ladder-fuel audit CSV to Firewise QA": "mfg-firewise-defensible-space-qa",
  "Flare/RTO gas composition, combustion temp & inlet/outlet THC to DRE & NHV": "mfg-flare-thermal-ox-dre-nhv",
  "Packaged food-waste depackager inbound loads & contamination % to billing tie": "mfg-foodwaste-depack-tipfee-tie",
  "Forest inventory DBH/species plots to Jenkins allometric biomass & tCO2e pool": "mfg-forest-carbon-allometric-tco2",
  "Irrigation water generic E. coli CFU/100mL CSV to FSMA GM <=126 & STV <=410": "mfg-fsma-ag-water-ecoli-gm-stv",
  "Produce harvest lbs/hr, field temp, target temp & respiration to cooling tons": "mfg-hydrocooler-78-cooling-btu",
  "Target N-P-K-Ca-Mg-S ppm + water alkalinity to A/B stock-tank salt grams": "mfg-hydroponic-ab-stock-ec-ppm",
  "Invasive species treatment polygons, cut-stump mix % & daily tank log to audit": "mfg-invasive-herbicide-polygon-log",
  "Irrigation well GPM, TDH ft & electric kWh / diesel gal/hr to pump efficiency": "mfg-irrig-pump-wire-to-water-eff",
  "Irrigation water Ca/Mg/Na meq/L & ECw + crop ECe to SAR & leaching fraction": "mfg-irrigation-sar-leaching-frac",
  "Plume pore volume, PCE/TCE mass & soil oxidant demand to ISCO permanganate kg": "mfg-isco-oxidant-stoich-dose",
  "Water plant 6-jar coagulant mg/L vs settled NTU turbidity & UV254 CSV to opt": "mfg-jar-test-alum-coagulant-opt",
  "Environmental lab EDD CSV (sample/method-blank/MS/MSD/LCS) to EPA data flags": "mfg-lab-edv-ms-msd-rpd-holdtime",
  "Landfill cell scale tons, aerial LiDAR void CY & cover soil to density & life": "mfg-landfill-airspace-compaction",
  "Landfill wellhead CH4/O2/temp CSV + NMOC lab ppm to NSPS WWW/XXX flare audit": "mfg-landfill-gas-nmoc-tier2-qa",
  "Layer barn daily egg counts, grading packout & feed CSV to hen-day % & FCR": "mfg-layer-flock-henday-packout",
  "Refinery/plant Method 21 valve/flange PPM CSV to 5/15-day LDAR repair clock": "mfg-ldar-method21-leak-repair",
  "Livestock trailer deck sqft, head weight class & NWS heat-index to TQA/BQA QA": "mfg-livestock-trailer-tqa-density",
  "Timber skid-trail slope % + stream crossings CSV to state BMP water-bar spacing": "mfg-logging-bmp-waterbar-culvert",
  "Sugarbush maple DBH inventory + daily sap Brix CSV to legal taps & syrup gal": "mfg-maple-sugarbush-tap-brix86"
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
