#!/usr/bin/env python3
"""Clean-room independent verifier for calibration-due-schedule."""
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
  "calibration-due-schedule": "calibration-due-schedule",
  "cnc-feeds-speeds-check": "cnc-feeds-speeds-check",
  "fastener-torque-table": "fastener-torque-table",
  "gdt-tolerance-stackup": "gdt-tolerance-stackup",
  "iso-thread-tap-drill-table": "iso-thread-tap-drill-table",
  "mfg-anodize-bath-titration-log": "mfg-anodize-bath-titration-log",
  "mfg-as568-oring-gland-calc": "mfg-as568-oring-gland-calc",
  "mfg-as9102-fai-balloon-tieout": "mfg-as9102-fai-balloon-tieout",
  "mfg-autoclave-composite-cure-qa": "mfg-autoclave-composite-cure-qa",
  "mfg-avl-aml-single-source-qa": "mfg-avl-aml-single-source-qa",
  "mfg-backflush-floor-stock-audit": "mfg-backflush-floor-stock-audit",
  "mfg-bearing-l10h-fatigue-life": "mfg-bearing-l10h-fatigue-life",
  "mfg-boiler-cooling-lsi-cycles": "mfg-boiler-cooling-lsi-cycles",
  "mfg-bom-cpl-dnp-bijection-qa": "mfg-bom-cpl-dnp-bijection-qa",
  "mfg-bom-std-cost-absorption": "mfg-bom-std-cost-absorption",
  "mfg-c0-zero-accept-sampling": "mfg-c0-zero-accept-sampling",
  "mfg-cable-hipot-continuity-qa": "mfg-cable-hipot-continuity-qa",
  "mfg-casting-chvorinov-riser-calc": "mfg-casting-chvorinov-riser-calc",
  "mfg-chiller-kwton-approach-qa": "mfg-chiller-kwton-approach-qa",
  "mfg-circlip-groove-thrust-qa": "mfg-circlip-groove-thrust-qa"
}
REQ_FIELDS = {
  "calibration-due-schedule": [
    "as_of"
  ],
  "cnc-feeds-speeds-check": [
    "sfm",
    "dia_mil",
    "flutes",
    "chip_1e4",
    "axial_mil",
    "max_rpm",
    "max_hp_milli"
  ],
  "fastener-torque-table": [
    "bolt",
    "grade",
    "lubed"
  ],
  "gdt-tolerance-stackup": [
    "part"
  ],
  "iso-thread-tap-drill-table": [
    "callouts"
  ],
  "mfg-anodize-bath-titration-log": [
    "spec_id"
  ],
  "mfg-as568-oring-gland-calc": [
    "spec_id",
    "dash",
    "service",
    "cs",
    "depth",
    "width",
    "swell"
  ],
  "mfg-as9102-fai-balloon-tieout": [
    "spec_id",
    "balloons",
    "rows"
  ],
  "mfg-autoclave-composite-cure-qa": [
    "spec_id"
  ],
  "mfg-avl-aml-single-source-qa": [
    "spec_id"
  ],
  "mfg-backflush-floor-stock-audit": [
    "bom_qty",
    "made",
    "issued"
  ],
  "mfg-bearing-l10h-fatigue-life": [
    "fr_n",
    "fa_n",
    "x_milli",
    "y_milli",
    "c_n",
    "rpm",
    "kind"
  ],
  "mfg-boiler-cooling-lsi-cycles": [
    "readings",
    "readings_csv"
  ],
  "mfg-bom-cpl-dnp-bijection-qa": [
    "items",
    "items_csv"
  ],
  "mfg-bom-std-cost-absorption": [
    "mat",
    "qty",
    "scrap_bp",
    "setup",
    "batch",
    "lmin",
    "lrate",
    "mmin",
    "mrate"
  ],
  "mfg-c0-zero-accept-sampling": [
    "lot_size",
    "aql"
  ],
  "mfg-cable-hipot-continuity-qa": [
    "leakage_ceiling_ua",
    "rows"
  ],
  "mfg-casting-chvorinov-riser-calc": [
    "casting_volume_cm3",
    "casting_area_cm2",
    "shrinkage_pct",
    "riser_volume_cm3",
    "riser_area_cm2"
  ],
  "mfg-chiller-kwton-approach-qa": [
    "clean_approach_f",
    "rows"
  ],
  "mfg-circlip-groove-thrust-qa": [
    "ring_type",
    "shaft_dia_mm",
    "groove_dia_um",
    "groove_width_um",
    "chamfer_um",
    "thrust_n"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "calibration-due-schedule": [
    "as_of",
    "gages",
    "inventory_csv"
  ],
  "cnc-feeds-speeds-check": [
    "axial_mil",
    "chip_1e4",
    "dia_mil",
    "flutes",
    "max_hp_milli",
    "max_rpm",
    "sfm"
  ],
  "fastener-torque-table": [
    "bolt",
    "grade",
    "lubed"
  ],
  "gdt-tolerance-stackup": [
    "dims",
    "dims_csv",
    "part"
  ],
  "iso-thread-tap-drill-table": [
    "callouts"
  ],
  "mfg-anodize-bath-titration-log": [
    "rows",
    "rows_csv",
    "spec_id"
  ],
  "mfg-as568-oring-gland-calc": [
    "cs",
    "dash",
    "depth",
    "service",
    "spec_id",
    "swell",
    "width"
  ],
  "mfg-as9102-fai-balloon-tieout": [
    "balloons",
    "rows",
    "spec_id"
  ],
  "mfg-autoclave-composite-cure-qa": [
    "rows",
    "rows_csv",
    "spec_id"
  ],
  "mfg-avl-aml-single-source-qa": [
    "rows",
    "rows_csv",
    "spec_id"
  ],
  "mfg-backflush-floor-stock-audit": [
    "bom_qty",
    "issued",
    "made"
  ],
  "mfg-bearing-l10h-fatigue-life": [
    "c_n",
    "fa_n",
    "fr_n",
    "kind",
    "rpm",
    "x_milli",
    "y_milli"
  ],
  "mfg-boiler-cooling-lsi-cycles": [
    "alk",
    "ca",
    "cl_b",
    "cl_m",
    "ev_m",
    "ph_m",
    "readings",
    "readings_csv",
    "t_c",
    "target_coc",
    "tds"
  ],
  "mfg-bom-cpl-dnp-bijection-qa": [
    "items",
    "items_csv"
  ],
  "mfg-bom-std-cost-absorption": [
    "batch",
    "lmin",
    "lrate",
    "mat",
    "mmin",
    "mrate",
    "qty",
    "scrap_bp",
    "setup"
  ],
  "mfg-c0-zero-accept-sampling": [
    "aql",
    "lot_size"
  ],
  "mfg-cable-hipot-continuity-qa": [
    "leakage_ceiling_ua",
    "rows",
    "rows_csv"
  ],
  "mfg-casting-chvorinov-riser-calc": [
    "casting_area_cm2",
    "casting_volume_cm3",
    "riser_area_cm2",
    "riser_volume_cm3",
    "shrinkage_pct"
  ],
  "mfg-chiller-kwton-approach-qa": [
    "clean_approach_f",
    "rows",
    "rows_csv"
  ],
  "mfg-circlip-groove-thrust-qa": [
    "chamfer_um",
    "groove_dia_um",
    "groove_width_um",
    "ring_type",
    "shaft_dia_mm",
    "thrust_n"
  ]
}.items()}
CSV_MODES = {
  "calibration-due-schedule": [
    "gages",
    "inventory_csv"
  ],
  "gdt-tolerance-stackup": [
    "dims",
    "dims_csv"
  ],
  "mfg-anodize-bath-titration-log": [
    "rows",
    "rows_csv"
  ],
  "mfg-autoclave-composite-cure-qa": [
    "rows",
    "rows_csv"
  ],
  "mfg-avl-aml-single-source-qa": [
    "rows",
    "rows_csv"
  ],
  "mfg-boiler-cooling-lsi-cycles": [
    "readings",
    "readings_csv"
  ],
  "mfg-bom-cpl-dnp-bijection-qa": [
    "items",
    "items_csv"
  ],
  "mfg-cable-hipot-continuity-qa": [
    "rows",
    "rows_csv"
  ],
  "mfg-chiller-kwton-approach-qa": [
    "rows",
    "rows_csv"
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

BOILER_FLAT = {"cl_b", "cl_m", "ph_m", "t_c", "alk", "ca", "tds", "ev_m", "target_coc"}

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
        if tid == "mfg-boiler-cooling-lsi-cycles":
            has_flat = bool(ks & BOILER_FLAT)
            if (jf in payload or cf in payload) and has_flat:
                return _H.inv(tid, "bad_shape")
            if jf not in payload and cf not in payload and BOILER_FLAT.issubset(ks) and all(payload[k] is not None for k in BOILER_FLAT):
                return None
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
    def fn_check_cal(tid, d, u):
        from datetime import timedelta
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_value")
        items = []
        if "inventory_csv" in d:
            rows = u.parse_csv(d.get("inventory_csv"), ("gage_id", "last_cal", "interval_days", "active"), 50)
            if not rows:
                return u.inv(tid, "bad_csv")
            for row in rows:
                gid = u.str_id(row[0], 40)
                last = u.parse_date(row[1])
                days = u.csv_int(row[2], 1, 3650)
                act = u.csv_bool(row[3])
                if None in (gid, last, days, act):
                    return u.inv(tid, "bad_csv")
                items.append((gid, last, days, act))
        elif "gages" in d:
            gs = d.get("gages")
            if type(gs) is not list or len(gs) < 1 or len(gs) > 50:
                return u.inv(tid, "bad_value")
            for g in gs:
                if type(g) is not dict:
                    return u.inv(tid, "bad_value")
                if not set(g.keys()).issubset({"gage_id", "last_cal", "interval_days", "active"}):
                    return u.inv(tid, "bad_value")
                gid = u.str_id(g.get("gage_id"), 40)
                last = u.parse_date(g.get("last_cal"))
                days = u.int_in(g.get("interval_days"), 1, 3650)
                act = g.get("active")
                if type(act) is not bool:
                    return u.inv(tid, "bad_value")
                if gid is None or last is None or days is None:
                    return u.inv(tid, "bad_value")
                items.append((gid, last, days, act))
        else:
            return u.inv(tid, "bad_shape")
        ids = [x[0] for x in items]
        if len(set(ids)) != len(ids):
            return u.inv(tid, "bad_value")
        out = []
        overdue_count = 0
        work = []
        for gid, last, days, act in items:
            nd = last + timedelta(days=days)
            dd = (nd - as_of).days
            od = bool(act and dd < 0)
            d30 = bool(act and dd >= 0 and dd <= 30)
            overdue_count += 1 if od else 0
            out.append({"gage_id": gid, "next_due": nd.isoformat(), "days_to_due": dd, "overdue": od, "due_30d": d30})
            if od or d30:
                work.append((nd, gid))
        work.sort(key=lambda x: (x[0], x[1]))
        return {
            "task_id": tid, "status": "valid", "as_of": as_of.isoformat(),
            "gages": out, "worklist": [g for _, g in work],
            "overdue_count": overdue_count, "worklist_count": len(work),
        }

    def fn_check_cnc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        bounds = {
            "sfm": (10, 2000), "dia_mil": (10, 4000), "flutes": (1, 12),
            "chip_1e4": (1, 500), "axial_mil": (10, 5000),
            "max_rpm": (100, 40000), "max_hp_milli": (10, 200000),
        }
        vals = {}
        for k, (lo, hi) in bounds.items():
            v = u.int_in(d.get(k), lo, hi)
            if v is None:
                return u.inv(tid, "bad_value")
            vals[k] = v
        rpm = u.div_he(vals["sfm"] * 3820, vals["dia_mil"])
        feed = u.div_he(rpm * vals["flutes"] * vals["chip_1e4"], 10000)
        hp = u.div_he(feed * vals["dia_mil"] * vals["axial_mil"] * 3, 10000)
        ok_r = rpm <= vals["max_rpm"]
        ok_h = hp <= vals["max_hp_milli"]
        res = {"task_id": tid, "status": "valid"}
        res["rpm"] = rpm
        res["feed_ipm"] = feed
        res["hp_milli"] = hp
        res["rpm_ok"] = ok_r
        res["hp_ok"] = ok_h
        res["within_caps"] = bool(ok_r and ok_h)
        return res

    def fn_check_bolt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        bolt = u.str_id(d.get("bolt"), 20)
        grade = u.int_in(d.get("grade"), 2, 8)
        lubed = d.get("lubed")
        if type(lubed) is not bool:
            lubed = None
        if bolt is None or grade is None or lubed is None:
            return u.inv(tid, "bad_value")
        table = {
            "1/4-20": {2: (2500, 1750), 5: (2500, 2700), 8: (2500, 3800)},
            "5/16-18": {2: (3125, 2900), 5: (3125, 4450), 8: (3125, 6350)},
            "3/8-16": {2: (3750, 4250), 5: (3750, 6550), 8: (3750, 9350)},
            "1/2-13": {2: (5000, 7850), 5: (5000, 12050), 8: (5000, 17150)},
        }
        if bolt not in table or grade not in table[bolt]:
            return u.inv(tid, "bad_value")
        dia, proof = table[bolt][grade]
        clamp = u.div_he(3 * proof, 4)
        dry = u.div_he(200 * dia * clamp, 120000)
        lub = u.div_he(160 * dia * clamp, 120000)
        dry_nm = u.div_he(dry * 1355818, 1000000)
        lub_nm = u.div_he(lub * 1355818, 1000000)
        return {
            "task_id": tid, "status": "valid", "bolt": bolt, "grade": grade, "lubed": lubed,
            "proof_load_lb": proof, "clamp_load_lb": clamp,
            "torque_dry_ftlb_milli": dry, "torque_lub_ftlb_milli": lub,
            "torque_dry_nm_milli": dry_nm, "torque_lub_nm_milli": lub_nm,
            "selected_ftlb_milli": lub if lubed else dry,
            "selected_nm_milli": lub_nm if lubed else dry_nm,
            "k_used_1000": 160 if lubed else 200,
        }

    def fn_check_gdt(tid, d, u):
        from math import isqrt
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        part = u.str_id(d.get("part"), 40)
        if part is None:
            return u.inv(tid, "bad_value")
        recs = []
        if "dims_csv" in d:
            rows = u.parse_csv(d.get("dims_csv"), ("feature", "nominal_mil", "tol_mil", "sign"), 50)
            if not rows:
                return u.inv(tid, "bad_csv")
            for r in rows:
                f = u.str_id(r[0], 40)
                n = u.csv_int(r[1], 0, 1000000)
                t = u.csv_int(r[2], 0, 1000000)
                s = u.csv_int(r[3], -1, 1)
                if f is None or n is None or t is None or s is None or s == 0:
                    return u.inv(tid, "bad_csv")
                recs.append((f, n, t, s))
        elif "dims" in d:
            ds = d.get("dims")
            if type(ds) is not list or len(ds) < 1 or len(ds) > 50:
                return u.inv(tid, "bad_value")
            for r in ds:
                if type(r) is not dict:
                    return u.inv(tid, "bad_value")
                if not set(r.keys()).issubset({"feature", "nominal_mil", "tol_mil", "sign"}):
                    return u.inv(tid, "bad_value")
                f = u.str_id(r.get("feature"), 40)
                n = u.int_in(r.get("nominal_mil"), 0, 1000000)
                t = u.int_in(r.get("tol_mil"), 0, 1000000)
                s = r.get("sign")
                if f is None or n is None or t is None or type(s) is not int or s not in (-1, 1):
                    return u.inv(tid, "bad_value")
                recs.append((f, n, t, s))
        else:
            return u.inv(tid, "bad_shape")
        names = [x[0] for x in recs]
        if len(set(names)) != len(names):
            return u.inv(tid, "bad_value")
        gap = 0
        tot = 0
        sq = 0
        for _, n, t, s in recs:
            gap += s * n
            tot += t
            sq += t * t
        rss = isqrt(sq)
        return {
            "task_id": tid, "status": "valid", "part": part,
            "nominal_gap_mil": gap, "wc_min_mil": gap - tot, "wc_max_mil": gap + tot,
            "wc_total_tol_mil": tot, "rss_sum_sq_mil2": sq, "rss_tol_mil": rss,
            "rss_min_mil": gap - rss, "rss_max_mil": gap + rss,
            "wc_min_positive": gap - tot >= 0, "rss_min_positive": gap - rss >= 0,
        }

    def fn_check_thread(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cs = d.get("callouts")
        if type(cs) is not list or len(cs) < 1 or len(cs) > 20:
            return u.inv(tid, "bad_value")
        table = {
            "M3": (3000, 2500, 3200, 3400), "M4": (4000, 3300, 4300, 4500),
            "M5": (5000, 4200, 5300, 5500), "M6": (6000, 5000, 6400, 6600),
            "M8": (8000, 6750, 8400, 9000), "M10": (10000, 8500, 10500, 11000),
            "M12": (12000, 10250, 13000, 13500), "M16": (16000, 14000, 17000, 17500),
            "#4-40": (2845, 2261, 3048, 3251), "#6-32": (3505, 2705, 3658, 3912),
            "#8-32": (4166, 3454, 4293, 4496), "#10-24": (4826, 3797, 4978, 5207),
            "#10-32": (4826, 4039, 4978, 5207), "1/4-20": (6350, 5105, 6528, 6756),
            "1/4-28": (6350, 5410, 6528, 6756), "5/16-18": (7938, 6528, 8204, 8433),
            "3/8-16": (9525, 7938, 9804, 10084), "1/2-13": (12700, 10716, 13081, 13487),
        }
        ids = []
        for c in cs:
            cid = u.str_id(c, 24)
            if cid is None or cid not in table or cid in ids:
                return u.inv(tid, "bad_value")
            ids.append(cid)
        rows = []
        for cid in ids:
            nom, tap, close, free = table[cid]
            csk = nom + nom
            row = {"callout": cid}
            for name, um in (("tap_drill", tap), ("close", close), ("free", free), ("csk", csk)):
                row[name + "_um"] = um
                row[name + "_mm_milli"] = um
                row[name + "_in_1e4"] = u.div_he(um * 50, 127)
            rows.append(row)
        return {"task_id": tid, "status": "valid", "rows": rows, "count": len(rows)}

    CHECK_FNS = {
        "calibration-due-schedule": fn_check_cal,
        "cnc-feeds-speeds-check": fn_check_cnc,
        "fastener-torque-table": fn_check_bolt,
        "gdt-tolerance-stackup": fn_check_gdt,
        "iso-thread-tap-drill-table": fn_check_thread,
    }
    return CHECK_FNS


def _init_b1():
    def check_anodize(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_row")
        sid = d.get("spec_id")
        if sid is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(sid, 80) is None:
            return u.inv(tid, "bad_row")
        hdr = ("tank", "vol", "acid", "al", "target", "maxal", "strength")
        recs = []
        if "rows" in d:
            raw = d.get("rows")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_row")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                tank = u.str_id(it.get("tank"), 40)
                nums = [u.int_in(it.get(k), 0, 10000000) for k in hdr[1:]]
                if tank is None or any(v is None for v in nums):
                    return u.inv(tid, "bad_row")
                vol, acid, al, target, maxal, strength = nums
                if vol < 1 or target < 1 or maxal < 1 or strength < 1:
                    return u.inv(tid, "bad_row")
                recs.append((vol, acid, al, target, maxal, strength))
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_row")
            pr = u.parse_csv(raw, hdr, 50)
            if pr is None:
                return u.inv(tid, "bad_row")
            if pr and list(pr[0]) == list(hdr):
                pr = pr[1:]
            if not pr:
                return u.inv(tid, "bad_row")
            for r in pr:
                if not isinstance(r, (list, tuple)) or len(r) != 7:
                    return u.inv(tid, "bad_row")
                tank = u.str_id(r[0], 40)
                nums = [u.csv_int(r[i], 0, 10000000) for i in range(1, 7)]
                if tank is None or any(v is None for v in nums):
                    return u.inv(tid, "bad_row")
                vol, acid, al, target, maxal, strength = nums
                if vol < 1 or target < 1 or maxal < 1 or strength < 1:
                    return u.inv(tid, "bad_row")
                recs.append((vol, acid, al, target, maxal, strength))
        else:
            return u.need(tid, ["rows"])
        if not recs:
            return u.inv(tid, "bad_row")
        out = []
        tl = 0
        tk = 0
        bad = 0
        for vol, acid, al, target, maxal, strength in recs:
            dfc = target - acid if target > acid else 0
            alx = al - maxal if al > maxal else 0
            al_l = u.div_he(vol * dfc, strength)
            al_kg = u.div_he(vol * dfc, 1000)
            al_ex = u.div_he(vol * alx, 1000)
            is_ok = al <= maxal
            if not is_ok:
                bad += 1
            tl += al_l
            tk += al_kg
            out.append({"add_l": al_l, "add_kg": al_kg, "al_excess_kg": al_ex, "al_ok": is_ok})
        return {"task_id": tid, "status": "valid", "added_l": tl, "added_kg": tk, "violations": bad, "rows": out}

    def check_oring(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_row")
        sid = d.get("spec_id")
        if sid is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(sid, 80) is None:
            return u.inv(tid, "bad_row")
        for k in ("dash", "service", "cs", "depth", "width", "swell"):
            if d.get(k) is None:
                return u.need(tid, [k])
        if u.str_id(d.get("dash"), 20) is None:
            return u.inv(tid, "bad_row")
        svc = d.get("service")
        if svc != "static" and svc != "dynamic":
            return u.inv(tid, "bad_row")
        cs = u.int_in(d.get("cs"), 1, 1000000)
        dep = u.int_in(d.get("depth"), 1, 1000000)
        wid = u.int_in(d.get("width"), 1, 1000000)
        sw = u.int_in(d.get("swell"), 0, 1000)
        if cs is None or dep is None or wid is None or sw is None:
            return u.inv(tid, "bad_row")
        sq = cs - dep
        sq_bp = -u.div_he(-sq * 10000, cs) if sq < 0 else u.div_he(sq * 10000, cs)
        lo, hi = (1500, 3000) if svc == "static" else (1000, 2000)
        sq_ok = lo <= sq_bp <= hi
        sw_cs = cs + u.div_he(cs * sw, 100)
        fill_bp = u.div_he(sw_cs * sw_cs * 355 * 10000, 4 * 113 * dep * wid)
        fill_ok = fill_bp <= 8500
        return {"task_id": tid, "status": "valid", "squeeze_bp": sq_bp, "fill_bp": fill_bp, "squeeze_ok": sq_ok, "fill_ok": fill_ok, "ok": sq_ok and fill_ok}

    def check_fai(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_row")
        sid = d.get("spec_id")
        if sid is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(sid, 80) is None:
            return u.inv(tid, "bad_row")
        bl = d.get("balloons")
        rw = d.get("rows")
        if bl is None:
            return u.need(tid, ["balloons"])
        if rw is None:
            return u.need(tid, ["rows"])
        if not isinstance(bl, list) or not isinstance(rw, list) or not bl or not rw:
            return u.inv(tid, "bad_row")
        bs = set()
        for x in bl:
            xi = u.int_in(x, 1, 1000000000)
            if xi is None or xi in bs:
                return u.inv(tid, "bad_row")
            bs.add(xi)
        rs = set()
        oot = uncal = miss = 0
        for it in rw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_row")
            b = u.int_in(it.get("b"), 1, 1000000000)
            lo = u.int_in(it.get("lo"), -1000000000, 1000000000)
            hi = u.int_in(it.get("hi"), -1000000000, 1000000000)
            if b is None or lo is None or hi is None or lo > hi or b in rs:
                return u.inv(tid, "bad_row")
            rs.add(b)
            if u.str_id(it.get("gage"), 40) is None:
                return u.inv(tid, "bad_row")
            cal = it.get("cal")
            if type(cal) is not bool:
                return u.inv(tid, "bad_row")
            act = it.get("act")
            if act is None:
                miss += 1
            else:
                ai = u.int_in(act, -1000000000, 1000000000)
                if ai is None:
                    return u.inv(tid, "bad_row")
                if ai < lo or ai > hi:
                    oot += 1
            if not cal:
                uncal += 1
        cov = bs == rs
        return {"task_id": tid, "status": "valid", "coverage_ok": cov, "oot_count": oot, "uncal_count": uncal, "missing_count": miss, "ok": cov and oot == 0 and uncal == 0 and miss == 0}

    def check_autoclave(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_row")
        sid = d.get("spec_id")
        if sid is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(sid, 80) is None:
            return u.inv(tid, "bad_row")
        hdr = ("run", "leak", "lag", "ramp", "dwell", "p", "lo", "hi", "rmin", "rmax", "dmin", "dmax")
        recs = []
        if "rows" in d:
            raw = d.get("rows")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_row")
            for it in raw:
                if not isinstance(it, dict) or u.str_id(it.get("run"), 40) is None:
                    return u.inv(tid, "bad_row")
                vals = [u.int_in(it.get(k), 0, 10000000) for k in hdr[1:]]
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                recs.append(tuple(vals))
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_row")
            pr = u.parse_csv(raw, hdr, 50)
            if pr is None:
                return u.inv(tid, "bad_row")
            if pr and list(pr[0]) == list(hdr):
                pr = pr[1:]
            if not pr:
                return u.inv(tid, "bad_row")
            for r in pr:
                if not isinstance(r, (list, tuple)) or len(r) != 12 or u.str_id(r[0], 40) is None:
                    return u.inv(tid, "bad_row")
                vals = [u.csv_int(r[i], 0, 10000000) for i in range(1, 12)]
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                recs.append(tuple(vals))
        else:
            return u.need(tid, ["rows"])
        if not recs:
            return u.inv(tid, "bad_row")
        flags = []
        for leak, lag, ramp, dwell, p, lo, hi, rmin, rmax, dmin, dmax in recs:
            er = ramp - lag
            ed = dwell - lag
            flags.append(leak <= 500 and rmin <= er <= rmax and dmin <= ed <= dmax and lo <= p <= hi)
        good = sum(1 for x in flags if x)
        return {"task_id": tid, "status": "valid", "ok_count": good, "fail_count": len(flags) - good, "ok": good == len(flags), "rows": flags}

    def check_aml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_row")
        sid = d.get("spec_id")
        if sid is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(sid, 80) is None:
            return u.inv(tid, "bad_row")
        recs = []
        if "rows" in d:
            raw = d.get("rows")
            if not isinstance(raw, list) or not raw:
                return u.inv(tid, "bad_row")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                ipn = u.str_id(it.get("ipn"), 40)
                mpn = u.str_id(it.get("mpn"), 40)
                st = it.get("status")
                q = it.get("qual")
                if ipn is None or mpn is None or st not in ("ACTIVE", "NRND", "EOL") or type(q) is not bool:
                    return u.inv(tid, "bad_row")
                recs.append((ipn, mpn, st, q))
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_row")
            hdr = ("ipn", "mpn", "status", "qual")
            pr = u.parse_csv(raw, hdr, 50)
            if pr is None:
                return u.inv(tid, "bad_row")
            if pr and list(pr[0]) == list(hdr):
                pr = pr[1:]
            if not pr:
                return u.inv(tid, "bad_row")
            for r in pr:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_row")
                ipn = u.str_id(r[0], 40)
                mpn = u.str_id(r[1], 40)
                st = r[2]
                q = u.csv_bool(r[3])
                if ipn is None or mpn is None or st not in ("ACTIVE", "NRND", "EOL") or q is None:
                    return u.inv(tid, "bad_row")
                recs.append((ipn, mpn, st, q))
        else:
            return u.need(tid, ["rows"])
        grp = {}
        for ipn, mpn, st, q in recs:
            g = grp.get(ipn)
            if g is None:
                g = [set(), 0, 0]
                grp[ipn] = g
            if q:
                g[0].add(mpn)
            if st == "NRND":
                g[1] += 1
            if st == "EOL":
                g[2] += 1
        zero = single = nr = eol = 0
        for g in grp.values():
            if not g[0]:
                zero += 1
            if len(g[0]) <= 1:
                single += 1
            nr += g[1]
            eol += g[2]
        return {"task_id": tid, "status": "valid", "line_count": len(recs), "ipn_count": len(grp), "nrnd_count": nr, "eol_count": eol, "zero_alt_count": zero, "single_source_count": single, "risk": nr > 0 or eol > 0 or zero > 0}

    CHECK_FNS = {
        "mfg-anodize-bath-titration-log": check_anodize,
        "mfg-as568-oring-gland-calc": check_oring,
        "mfg-as9102-fai-balloon-tieout": check_fai,
        "mfg-autoclave-composite-cure-qa": check_autoclave,
        "mfg-avl-aml-single-source-qa": check_aml,
    }
    return CHECK_FNS


def _init_b2():
    def c_backflush(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            keys = ("bom_qty", "made", "issued")
            miss = [k for k in keys if k not in d or d.get(k) is None]
            if miss:
                return u.need(tid, miss)
            bom = u.int_in(d["bom_qty"], 0, 1000000000)
            done = u.int_in(d["made"], 0, 1000000000)
            drew = u.int_in(d["issued"], 0, 1000000000000)
            if bom is None or done is None or drew is None:
                return u.inv(tid, "bad_int")
            need = bom * done
            diff = drew - need
            loss = diff if diff > 0 else 0
            return {"task_id": tid, "status": "valid", "expected": need, "issued": drew, "delta": diff, "unrecorded_scrap": loss}
        except Exception:
            return u.inv(tid, "malformed")

    def c_bearing(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            keys = ("fr_n", "fa_n", "x_milli", "y_milli", "c_n", "rpm", "kind")
            miss = [k for k in keys if k not in d or d.get(k) is None]
            if miss:
                return u.need(tid, miss)
            fr = u.int_in(d["fr_n"], 0, 1000000000)
            fa = u.int_in(d["fa_n"], 0, 1000000000)
            xm = u.int_in(d["x_milli"], 0, 1000000)
            ym = u.int_in(d["y_milli"], 0, 1000000)
            cap = u.int_in(d["c_n"], 1, 1000000000000)
            spin = u.int_in(d["rpm"], 1, 10000000)
            typ = d["kind"]
            if fr is None or fa is None or xm is None or ym is None or cap is None or spin is None:
                return u.inv(tid, "bad_int")
            if not isinstance(typ, str) or typ not in ("ball", "roller"):
                return u.inv(tid, "bad_kind")
            load_m = xm * fr + ym * fa
            if load_m <= 0:
                return u.inv(tid, "zero_load")

            def cbrt_even(num, den):
                lo = 0
                hi = 1
                while hi * hi * hi * den <= num:
                    hi <<= 1
                while lo + 1 < hi:
                    mid = (lo + hi) >> 1
                    if mid * mid * mid * den <= num:
                        lo = mid
                    else:
                        hi = mid
                t = lo
                a = 8 * num
                b = den * ((2 * t + 1) ** 3)
                if a > b:
                    return t + 1
                if a < b:
                    return t
                return t if t % 2 == 0 else t + 1

            if typ == "ball":
                cube = cap * cap * cap
                rev = u.div_he(10 ** 15 * cube, load_m ** 3)
                hrs = u.div_he(10 ** 15 * cube, 60 * spin * (load_m ** 3))
            else:
                tenth = cap ** 10
                load10 = load_m ** 10
                rev = cbrt_even(10 ** 48 * tenth, load10)
                hrs = cbrt_even(10 ** 48 * tenth, (60 * spin) ** 3 * load10)
            return {"task_id": tid, "status": "valid", "p_milli": load_m, "l10_rev": rev, "l10h": hrs}
        except Exception:
            return u.inv(tid, "malformed")

    def c_boiler(tid, d, u):
        try:
            from decimal import Decimal, localcontext, ROUND_HALF_EVEN
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            cols = ("cl_b", "cl_m", "ph_m", "t_c", "alk", "ca", "tds", "ev_m", "target_coc")
            lim = ((1, 10 ** 9), (1, 10 ** 9), (0, 14000), (-50, 200), (1, 10 ** 9), (1, 10 ** 9), (1, 10 ** 9), (0, 10 ** 12), (1001, 10 ** 9))
            got = None
            if "readings_csv" in d and d.get("readings_csv") is not None:
                raw = d.get("readings_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_csv")
                rows = u.parse_csv(raw, cols, max_rows=50)
                if rows is None or not isinstance(rows, list):
                    return u.inv(tid, "bad_csv")
                if len(rows) > 0 and isinstance(rows[0], list) and tuple(str(x) for x in rows[0]) == cols:
                    rows = rows[1:]
                if len(rows) != 1 or not isinstance(rows[0], list) or len(rows[0]) != 9:
                    return u.inv(tid, "bad_csv")
                got = []
                for i in range(9):
                    v = u.csv_int(rows[0][i], lim[i][0], lim[i][1])
                    if v is None:
                        return u.inv(tid, "bad_csv_int")
                    got.append(v)
            elif "readings" in d and d.get("readings") is not None:
                rec = d.get("readings")
                if isinstance(rec, list):
                    if len(rec) != 1:
                        return u.inv(tid, "bad_readings")
                    rec = rec[0]
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_readings")
                miss = [k for k in cols if k not in rec or rec.get(k) is None]
                if miss:
                    return u.need(tid, miss)
                got = []
                for i, k in enumerate(cols):
                    v = u.int_in(rec.get(k), lim[i][0], lim[i][1])
                    if v is None:
                        return u.inv(tid, "bad_int")
                    got.append(v)
            elif all(k in d for k in cols):
                got = []
                for i, k in enumerate(cols):
                    v = u.int_in(d.get(k), lim[i][0], lim[i][1])
                    if v is None:
                        return u.inv(tid, "bad_int")
                    got.append(v)
            else:
                return u.need(tid, ["readings", "readings_csv"])
            cb, cm, phm, tc, al, ca, td, ev, tgt = got
            if cb <= cm:
                return u.inv(tid, "bad_coc")
            ratio = u.div_he(cb * 1000, cm)
            if ratio <= 1000 or tgt <= 1000:
                return u.inv(tid, "bad_coc")
            blow = u.div_he(ev * 1000, ratio - 1000)
            targ_blow = u.div_he(ev * 1000, tgt - 1000)
            save = blow - targ_blow
            with localcontext() as ctx:
                ctx.prec = 50
                aa = (Decimal(td).log10() - Decimal(1)) / Decimal(10)
                bb = Decimal("-13.12") * (Decimal(tc) + Decimal("273.15")).log10() + Decimal("34.55")
                cc = Decimal(ca).log10() - Decimal("0.4")
                dd = Decimal(al).log10()
                phs_val = Decimal("9.3") + aa + bb - cc - dd
                lsi_val = Decimal(phm) / Decimal(1000) - phs_val
                lsi_int = int((lsi_val * Decimal(1000)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
                phs_int = int((phs_val * Decimal(1000)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
            return {"task_id": tid, "status": "valid", "coc_milli": ratio, "lsi_milli": lsi_int, "phs_milli": phs_int, "blowdown_milli": blow, "target_blowdown_milli": targ_blow, "savings_milli": save}
        except Exception:
            return u.inv(tid, "malformed")

    def c_bom(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            cols = ("ref", "bom", "dnp", "cpl")
            recs = None
            if "items_csv" in d and d.get("items_csv") is not None:
                raw = d.get("items_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_csv")
                rows = u.parse_csv(raw, cols, max_rows=200)
                if rows is None or not isinstance(rows, list) or len(rows) == 0 or len(rows) > 200:
                    return u.inv(tid, "bad_csv")
                if isinstance(rows[0], list) and tuple(str(x) for x in rows[0]) == cols:
                    rows = rows[1:]
                if len(rows) == 0:
                    return u.inv(tid, "bad_csv")
                recs = []
                for row in rows:
                    if not isinstance(row, list) or len(row) != 4:
                        return u.inv(tid, "bad_csv")
                    ref = u.str_id(row[0], 80)
                    b = u.csv_bool(row[1])
                    dn = u.csv_bool(row[2])
                    c = u.csv_bool(row[3])
                    if ref is None or b is None or dn is None or c is None:
                        return u.inv(tid, "bad_csv")
                    recs.append((ref, b, dn, c))
            elif "items" in d and d.get("items") is not None:
                items = d.get("items")
                if not isinstance(items, list) or len(items) == 0 or len(items) > 200:
                    return u.inv(tid, "bad_items")
                recs = []
                for row in items:
                    if not isinstance(row, dict):
                        return u.inv(tid, "bad_items")
                    miss = [k for k in cols if k not in row or row.get(k) is None]
                    if miss:
                        return u.need(tid, miss)
                    ref = u.str_id(row.get("ref"), 80)
                    b = row.get("bom")
                    dn = row.get("dnp")
                    c = row.get("cpl")
                    if ref is None or not isinstance(b, bool) or not isinstance(dn, bool) or not isinstance(c, bool):
                        return u.inv(tid, "bad_items")
                    recs.append((ref, b, dn, c))
            else:
                return u.need(tid, ["items", "items_csv"])
            active = set()
            placed = set()
            seen = set()
            dup = set()
            for ref, b, dn, c in recs:
                if ref in seen:
                    dup.add(ref)
                else:
                    seen.add(ref)
                if b and not dn:
                    active.add(ref)
                if c:
                    placed.add(ref)
            missing = sorted(active - placed)
            extra = sorted(placed - active)
            bij = not missing and not extra and not dup
            return {"task_id": tid, "status": "valid", "bijection": bij, "bom_active": len(active), "cpl_placed": len(placed), "missing_in_cpl": missing, "extra_in_cpl": extra, "duplicates": sorted(dup)}
        except Exception:
            return u.inv(tid, "malformed")

    def c_cost(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            keys = ("mat", "qty", "scrap_bp", "setup", "batch", "lmin", "lrate", "mmin", "mrate")
            miss = [k for k in keys if k not in d or d.get(k) is None]
            if miss:
                return u.need(tid, miss)
            mat = u.int_in(d["mat"], 0, 10 ** 12)
            qty = u.int_in(d["qty"], 0, 10 ** 9)
            scrap = u.int_in(d["scrap_bp"], 0, 100000)
            setup = u.int_in(d["setup"], 0, 10 ** 15)
            batch = u.int_in(d["batch"], 1, 10 ** 9)
            lmin = u.int_in(d["lmin"], 0, 10 ** 12)
            lrate = u.int_in(d["lrate"], 0, 10 ** 12)
            mmin = u.int_in(d["mmin"], 0, 10 ** 12)
            mrate = u.int_in(d["mrate"], 0, 10 ** 12)
            if mat is None or qty is None or scrap is None or setup is None or batch is None or lmin is None or lrate is None or mmin is None or mrate is None:
                return u.inv(tid, "bad_int")
            mat_c = u.div_he(mat * qty * (10000 + scrap), 10000)
            setup_c = u.div_he(setup, batch)
            labor_c = u.div_he(lmin * lrate, 60)
            mach_c = u.div_he(mmin * mrate, 60)
            total = mat_c + setup_c + labor_c + mach_c
            return {"task_id": tid, "status": "valid", "material_cents": mat_c, "setup_cents": setup_c, "labor_cents": labor_c, "machine_cents": mach_c, "total_cents": total}
        except Exception:
            return u.inv(tid, "malformed")

    CHECK_FNS = {
        "mfg-backflush-floor-stock-audit": c_backflush,
        "mfg-bearing-l10h-fatigue-life": c_bearing,
        "mfg-boiler-cooling-lsi-cycles": c_boiler,
        "mfg-bom-cpl-dnp-bijection-qa": c_bom,
        "mfg-bom-std-cost-absorption": c_cost,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_c0(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = []
        for k in ("lot_size", "aql"):
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, sorted(absent))
        lot_n = u.int_in(d.get("lot_size"), 2, 100000000)
        aql_s = u.str_id(d.get("aql"), 16)
        if lot_n is None or aql_s is None:
            return u.inv(tid, "bad_field_type")
        lookup = {
            "0.065": (55, 70, 85, 95, 110, 125, 140, 155, 170),
            "0.10": (48, 60, 72, 82, 95, 108, 120, 132, 145),
            "0.15": (40, 50, 60, 70, 80, 90, 100, 110, 120),
            "0.25": (32, 40, 48, 55, 65, 72, 80, 88, 96),
            "0.40": (25, 32, 38, 45, 52, 58, 64, 70, 78),
            "0.65": (20, 25, 30, 35, 42, 47, 52, 57, 62),
            "1.0": (16, 20, 24, 28, 33, 37, 41, 45, 50),
            "1.5": (13, 16, 19, 22, 26, 29, 32, 35, 38),
            "2.5": (10, 12, 15, 17, 20, 22, 25, 27, 30),
            "4.0": (8, 10, 12, 14, 16, 18, 20, 22, 24),
            "6.5": (6, 8, 9, 10, 12, 13, 15, 16, 18),
        }
        sizes = lookup.get(aql_s)
        if sizes is None:
            return u.inv(tid, "bad_aql")
        edges = (90, 150, 280, 500, 1200, 3200, 10000, 35000, 100000000)
        bracket = 0
        while bracket < 8 and lot_n > edges[bracket]:
            bracket += 1
        return {"task_id": tid, "status": "valid", "sample_size": sizes[bracket], "accept": 0, "reject_defects": 1, "verdict": "zero_defects_required"}

    def fn_check_cable(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = []
        if "leakage_ceiling_ua" not in d:
            absent.append("leakage_ceiling_ua")
        if "rows" not in d and "rows_csv" not in d:
            absent.append("rows")
        if absent:
            return u.need(tid, sorted(absent))
        lim = u.int_in(d.get("leakage_ceiling_ua"), 1, 100000000)
        if lim is None:
            return u.inv(tid, "bad_ceiling")
        recs = []
        if "rows" in d:
            arr = d.get("rows")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_rows")
            for obj in arr:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_row")
                a = u.str_id(obj.get("serial"), 80)
                b = u.int_in(obj.get("opens"), 0, 100000000)
                c = u.int_in(obj.get("shorts"), 0, 100000000)
                e = u.int_in(obj.get("leakage_ua"), 0, 100000000)
                f = u.int_in(obj.get("ir_mohm"), 0, 100000000)
                if a is None or b is None or c is None or e is None or f is None:
                    return u.inv(tid, "bad_row")
                recs.append((a, b, c, e, f))
        else:
            text = d.get("rows_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(text, ("serial", "opens", "shorts", "leakage_ua", "ir_mohm"), 50)
            if table is None or len(table) == 0:
                return u.inv(tid, "bad_csv")
            for line in table:
                if not isinstance(line, list) or len(line) < 5:
                    return u.inv(tid, "bad_csv_row")
                a = u.str_id(line[0], 80)
                b = u.csv_int(line[1], 0, 100000000)
                c = u.csv_int(line[2], 0, 100000000)
                e = u.csv_int(line[3], 0, 100000000)
                f = u.csv_int(line[4], 0, 100000000)
                if a is None or b is None or c is None or e is None or f is None:
                    return u.inv(tid, "bad_csv_row")
                recs.append((a, b, c, e, f))
        seen = set()
        for rec in recs:
            if rec[0] in seen:
                return u.inv(tid, "duplicate_serial")
            seen.add(rec[0])
        log = []
        bad = []
        for a, b, c, e, f in recs:
            ok = b == 0 and c == 0 and e <= lim and f >= 100
            log.append(a + (":pass" if ok else ":fail"))
            if not ok:
                bad.append(a)
        return {"task_id": tid, "status": "valid", "serial_count": len(recs), "overall": "pass" if not bad else "fail", "failed_serials": sorted(bad), "serial_log": log}

    def fn_check_chvorinov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("casting_volume_cm3", "casting_area_cm2", "shrinkage_pct", "riser_volume_cm3", "riser_area_cm2")
        absent = []
        for k in req:
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, sorted(absent))
        cv = u.int_in(d.get("casting_volume_cm3"), 1, 1000000000)
        ca = u.int_in(d.get("casting_area_cm2"), 1, 1000000000)
        sp = u.int_in(d.get("shrinkage_pct"), 0, 100)
        rv = u.int_in(d.get("riser_volume_cm3"), 1, 1000000000)
        ra = u.int_in(d.get("riser_area_cm2"), 1, 1000000000)
        if cv is None or ca is None or sp is None or rv is None or ra is None:
            return u.inv(tid, "bad_field")
        mod = 5 * rv * ca >= 6 * cv * ra
        need = (cv * sp + 99) // 100
        feed = rv >= need
        return {"task_id": tid, "status": "valid", "modulus_ok": mod, "feed_ok": feed, "required_feed_cm3": need, "verdict": "pass" if mod and feed else "fail"}

    def fn_check_chiller(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = []
        if "clean_approach_f" not in d:
            absent.append("clean_approach_f")
        if "rows" not in d and "rows_csv" not in d:
            absent.append("rows")
        if absent:
            return u.need(tid, sorted(absent))
        clean = u.int_in(d.get("clean_approach_f"), 0, 1000)
        if clean is None:
            return u.inv(tid, "bad_baseline")
        data = []
        if "rows" in d:
            arr = d.get("rows")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_rows")
            for obj in arr:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_row")
                a = u.str_id(obj.get("timestamp"), 80)
                b = u.int_in(obj.get("tons"), 1, 1000000)
                c = u.int_in(obj.get("kw"), 1, 1000000)
                e = u.int_in(obj.get("evap_f"), -100, 300)
                f = u.int_in(obj.get("cond_f"), -100, 500)
                if a is None or b is None or c is None or e is None or f is None or f <= e:
                    return u.inv(tid, "bad_row")
                data.append((a, b, c, e, f))
        else:
            text = d.get("rows_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(text, ("timestamp", "tons", "kw", "evap_f", "cond_f"), 50)
            if table is None or len(table) == 0:
                return u.inv(tid, "bad_csv")
            for line in table:
                if not isinstance(line, list) or len(line) < 5:
                    return u.inv(tid, "bad_csv_row")
                a = u.str_id(line[0], 80)
                b = u.csv_int(line[1], 1, 1000000)
                c = u.csv_int(line[2], 1, 1000000)
                e = u.csv_int(line[3], -100, 300)
                f = u.csv_int(line[4], -100, 500)
                if a is None or b is None or c is None or e is None or f is None or f <= e:
                    return u.inv(tid, "bad_csv_row")
                data.append((a, b, c, e, f))
        out = []
        cop_sum = 0
        kwt_sum = 0
        app_max = -1000000
        flags = 0
        for a, b, c, e, f in data:
            app = f - e
            cop = u.div_he(b * 12000 * 100, c * 3412)
            kwt = u.div_he(c * 100, b)
            flag = app > clean + 3
            if flag:
                flags += 1
            cop_sum += cop
            kwt_sum += kwt
            if app > app_max:
                app_max = app
            out.append({"timestamp": a, "approach_f": app, "cop_x100": cop, "kwton_x100": kwt, "fouling": flag})
        cnt = len(data)
        return {"task_id": tid, "status": "valid", "row_count": cnt, "cop_x100_avg": u.div_he(cop_sum, cnt), "kwton_x100_avg": u.div_he(kwt_sum, cnt), "max_approach_f": app_max, "fouling_count": flags, "rows": out, "verdict": "evaluated"}

    def fn_check_circlip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ring_type", "shaft_dia_mm", "groove_dia_um", "groove_width_um", "chamfer_um", "thrust_n")
        absent = []
        for k in req:
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, sorted(absent))
        kind = u.str_id(d.get("ring_type"), 16)
        dn = u.int_in(d.get("shaft_dia_mm"), 1, 1000)
        gdia = u.int_in(d.get("groove_dia_um"), 1, 1000000)
        gwid = u.int_in(d.get("groove_width_um"), 1, 100000)
        cham = u.int_in(d.get("chamfer_um"), 0, 100000)
        load = u.int_in(d.get("thrust_n"), 1, 1000000000)
        if kind is None or dn is None or gdia is None or gwid is None or cham is None or load is None:
            return u.inv(tid, "bad_field")
        if kind not in ("din471", "din472"):
            return u.inv(tid, "bad_ring_type")
        catalog = {
            ("din471", 10): (9300, 9600, 1000, 1200, 300),
            ("din471", 12): (11000, 11300, 1000, 1200, 300),
            ("din471", 15): (13800, 14200, 1000, 1300, 400),
            ("din471", 20): (18600, 19000, 1100, 1400, 500),
            ("din471", 25): (23300, 23800, 1200, 1500, 500),
            ("din471", 30): (28000, 28600, 1500, 1800, 600),
            ("din471", 40): (37500, 38200, 1500, 1900, 600),
            ("din471", 50): (47200, 48000, 2000, 2400, 700),
            ("din472", 10): (10400, 10800, 1000, 1300, 300),
            ("din472", 12): (12500, 12900, 1000, 1300, 300),
            ("din472", 15): (15500, 16000, 1100, 1400, 400),
            ("din472", 20): (20800, 21400, 1200, 1500, 500),
            ("din472", 25): (26000, 26600, 1300, 1600, 500),
            ("din472", 30): (31000, 31800, 1500, 1800, 600),
            ("din472", 40): (41800, 42600, 1600, 2000, 600),
            ("din472", 50): (52000, 53000, 1900, 2300, 700),
        }
        bounds = catalog.get((kind, dn))
        if bounds is None:
            return u.inv(tid, "unknown_catalog_size")
        dims = bounds[0] <= gdia <= bounds[1] and bounds[2] <= gwid <= bounds[3] and cham <= bounds[4]
        area_mm2 = u.div_he(355 * gdia * gwid, 113 * 1000000)
        cap_n = area_mm2 * 200
        sf_x100 = u.div_he(cap_n * 100, load)
        shear = sf_x100 >= 150
        return {"task_id": tid, "status": "valid", "dims_ok": dims, "shear_sf_x100": sf_x100, "shear_ok": shear, "verdict": "pass" if dims and shear else "fail"}

    CHECK_FNS = {
        "mfg-c0-zero-accept-sampling": fn_check_c0,
        "mfg-cable-hipot-continuity-qa": fn_check_cable,
        "mfg-casting-chvorinov-riser-calc": fn_check_chvorinov,
        "mfg-chiller-kwton-approach-qa": fn_check_chiller,
        "mfg-circlip-groove-thrust-qa": fn_check_circlip,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Gage/instrument inventory CSV to out-of-cal & 30-day due schedule": "calibration-due-schedule",
  "Tool diameter, flutes, SFM & chipload to verified RPM & feedrate JSON": "cnc-feeds-speeds-check",
  "Bolt size, grade & lubrication spec to clamp-load & torque table JSON": "fastener-torque-table",
  "Part dimension chain CSV to worst-case & RSS tolerance stack-up JSON": "gdt-tolerance-stackup",
  "Metric/UNC/UNF tapped-hole list to 75% thread tap-drill & clearance table": "iso-thread-tap-drill-table",
  "Anodize/etch/passivate tank titration CSV to acid g/L & amp-hr dose plan": "mfg-anodize-bath-titration-log",
  "AS568 O-ring dash size + static/dynamic groove dims to squeeze & gland-fill %": "mfg-as568-oring-gland-calc",
  "AS9102 First Article Form 3 characteristics vs drawing balloons to FAI QA": "mfg-as9102-fai-balloon-tieout",
  "Composite autoclave vacuum-bag & thermocouple CSV to cure-spec audit": "mfg-autoclave-composite-cure-qa",
  "BOM + Approved Manufacturer List CSV to single-source & lifecycle risk log": "mfg-avl-aml-single-source-qa",
  "Finished production completions vs floor-stock counts to backflush variance": "mfg-backflush-floor-stock-audit",
  "Radial/axial bearing loads, RPM & dynamic C to ISO 281 L10h fatigue hours": "mfg-bearing-l10h-fatigue-life",
  "Cooling-tower/boiler makeup vs blowdown chemistry CSV to CoC & Langelier LSI": "mfg-boiler-cooling-lsi-cycles",
  "PCB BOM CSV vs Pick-and-Place CPL CSV to DNP & designator bijection audit": "mfg-bom-cpl-dnp-bijection-qa",
  "Multi-level BOM + routing labor/overhead rates to rolled-up SKU unit cost": "mfg-bom-std-cost-absorption",
  "Incoming lot sizes + AQL specs to Squeglia C=0 zero-acceptance sample size": "mfg-c0-zero-accept-sampling",
  "Cable tester continuity & Hi-Pot leakage CSV to pass/fail & serial log": "mfg-cable-hipot-continuity-qa",
  "Casting geometry V/A modulus + shrinkage % to Chvorinov riser sizing math": "mfg-casting-chvorinov-riser-calc",
  "Plant chiller log CSV (tonnage, kW, evap/cond temps) to kW/ton & fouling trend": "mfg-chiller-kwton-approach-qa",
  "Shaft/bore diameters + axial thrust load to DIN 471/472 retaining-ring check": "mfg-circlip-groove-thrust-qa"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
