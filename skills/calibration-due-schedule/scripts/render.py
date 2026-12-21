#!/usr/bin/env python3
"""Deterministic renderer for calibration-due-schedule."""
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
    def fn_render_cal(tid, d, u):
        from datetime import timedelta
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_value")
        if "inventory_csv" in d:
            rows = u.parse_csv(d.get("inventory_csv"), ("gage_id", "last_cal", "interval_days", "active"), 50)
            if rows is None or not rows:
                return u.inv(tid, "bad_csv")
            parsed = []
            for r in rows:
                gid = u.str_id(r[0], 40)
                last = u.parse_date(r[1])
                days = u.csv_int(r[2], 1, 3650)
                act = u.csv_bool(r[3])
                if gid is None or last is None or days is None or act is None:
                    return u.inv(tid, "bad_csv")
                parsed.append((gid, last, days, act))
        elif "gages" in d:
            gs = d.get("gages")
            if type(gs) is not list or not (1 <= len(gs) <= 50):
                return u.inv(tid, "bad_value")
            parsed = []
            for g in gs:
                if type(g) is not dict or not set(g.keys()).issubset({"gage_id", "last_cal", "interval_days", "active"}):
                    return u.inv(tid, "bad_value")
                gid = u.str_id(g.get("gage_id"), 40)
                last = u.parse_date(g.get("last_cal"))
                days = u.int_in(g.get("interval_days"), 1, 3650)
                act = g.get("active")
                if type(act) is not bool:
                    act = None
                if gid is None or last is None or days is None or act is None:
                    return u.inv(tid, "bad_value")
                parsed.append((gid, last, days, act))
        else:
            return u.inv(tid, "bad_shape")
        seen = set()
        for gid, _, _, _ in parsed:
            if gid in seen:
                return u.inv(tid, "bad_value")
            seen.add(gid)
        gages = []
        work = []
        overdue_count = 0
        for gid, last, days, act in parsed:
            nd = last + timedelta(days=days)
            dd = (nd - as_of).days
            od = bool(act and dd < 0)
            d30 = bool(act and 0 <= dd <= 30)
            if od:
                overdue_count += 1
            gages.append({"gage_id": gid, "next_due": nd.isoformat(), "days_to_due": dd, "overdue": od, "due_30d": d30})
            if od or d30:
                work.append((nd, gid))
        work.sort()
        return {
            "task_id": tid, "status": "valid", "as_of": as_of.isoformat(),
            "gages": gages, "worklist": [g for _, g in work],
            "overdue_count": overdue_count, "worklist_count": len(work),
        }

    def fn_render_cnc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        sfm = u.int_in(d.get("sfm"), 10, 2000)
        dia = u.int_in(d.get("dia_mil"), 10, 4000)
        flutes = u.int_in(d.get("flutes"), 1, 12)
        chip = u.int_in(d.get("chip_1e4"), 1, 500)
        axial = u.int_in(d.get("axial_mil"), 10, 5000)
        max_rpm = u.int_in(d.get("max_rpm"), 100, 40000)
        max_hp = u.int_in(d.get("max_hp_milli"), 10, 200000)
        if None in (sfm, dia, flutes, chip, axial, max_rpm, max_hp):
            return u.inv(tid, "bad_value")
        rpm = u.div_he(sfm * 3820, dia)
        feed = u.div_he(rpm * flutes * chip, 10000)
        hp = u.div_he(feed * dia * axial * 3, 10000)
        rpm_ok = rpm <= max_rpm
        hp_ok = hp <= max_hp
        return {
            "task_id": tid, "status": "valid", "rpm": rpm, "feed_ipm": feed,
            "hp_milli": hp, "rpm_ok": rpm_ok, "hp_ok": hp_ok,
            "within_caps": bool(rpm_ok and hp_ok),
        }

    def fn_render_bolt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        bolt = u.str_id(d.get("bolt"), 20)
        grade = u.int_in(d.get("grade"), 2, 8)
        lubed = d.get("lubed")
        if type(lubed) is not bool:
            lubed = None
        tbl = {
            ("1/4-20", 2): (2500, 1750), ("1/4-20", 5): (2500, 2700), ("1/4-20", 8): (2500, 3800),
            ("5/16-18", 2): (3125, 2900), ("5/16-18", 5): (3125, 4450), ("5/16-18", 8): (3125, 6350),
            ("3/8-16", 2): (3750, 4250), ("3/8-16", 5): (3750, 6550), ("3/8-16", 8): (3750, 9350),
            ("1/2-13", 2): (5000, 7850), ("1/2-13", 5): (5000, 12050), ("1/2-13", 8): (5000, 17150),
        }
        if bolt is None or grade is None or lubed is None or (bolt, grade) not in tbl:
            return u.inv(tid, "bad_value")
        dia, proof = tbl[(bolt, grade)]
        clamp = u.div_he(proof * 3, 4)
        dry_m = u.div_he(200 * dia * clamp, 120000)
        lub_m = u.div_he(160 * dia * clamp, 120000)
        dry_nm = u.div_he(dry_m * 1355818, 1000000)
        lub_nm = u.div_he(lub_m * 1355818, 1000000)
        return {
            "task_id": tid, "status": "valid", "bolt": bolt, "grade": grade, "lubed": lubed,
            "proof_load_lb": proof, "clamp_load_lb": clamp,
            "torque_dry_ftlb_milli": dry_m, "torque_lub_ftlb_milli": lub_m,
            "torque_dry_nm_milli": dry_nm, "torque_lub_nm_milli": lub_nm,
            "selected_ftlb_milli": lub_m if lubed else dry_m,
            "selected_nm_milli": lub_nm if lubed else dry_nm,
            "k_used_1000": 160 if lubed else 200,
        }

    def fn_render_gdt(tid, d, u):
        from math import isqrt
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        part = u.str_id(d.get("part"), 40)
        if part is None:
            return u.inv(tid, "bad_value")
        if "dims_csv" in d:
            rows = u.parse_csv(d.get("dims_csv"), ("feature", "nominal_mil", "tol_mil", "sign"), 50)
            if rows is None or not rows:
                return u.inv(tid, "bad_csv")
            parsed = []
            for r in rows:
                f = u.str_id(r[0], 40)
                n = u.csv_int(r[1], 0, 1000000)
                t = u.csv_int(r[2], 0, 1000000)
                s = u.csv_int(r[3], -1, 1)
                if f is None or n is None or t is None or s is None or s not in (-1, 1):
                    return u.inv(tid, "bad_csv")
                parsed.append((f, n, t, s))
        elif "dims" in d:
            ds = d.get("dims")
            if type(ds) is not list or not (1 <= len(ds) <= 50):
                return u.inv(tid, "bad_value")
            parsed = []
            for r in ds:
                if type(r) is not dict or not set(r.keys()).issubset({"feature", "nominal_mil", "tol_mil", "sign"}):
                    return u.inv(tid, "bad_value")
                f = u.str_id(r.get("feature"), 40)
                n = u.int_in(r.get("nominal_mil"), 0, 1000000)
                t = u.int_in(r.get("tol_mil"), 0, 1000000)
                s = r.get("sign")
                if type(s) is not int or s not in (-1, 1):
                    return u.inv(tid, "bad_value")
                if f is None or n is None or t is None:
                    return u.inv(tid, "bad_value")
                parsed.append((f, n, t, s))
        else:
            return u.inv(tid, "bad_shape")
        feats = set()
        for f, _, _, _ in parsed:
            if f in feats:
                return u.inv(tid, "bad_value")
            feats.add(f)
        gap = sum(s * n for _, n, _, s in parsed)
        tot = sum(t for _, _, t, _ in parsed)
        sq = sum(t * t for _, _, t, _ in parsed)
        rss = isqrt(sq)
        return {
            "task_id": tid, "status": "valid", "part": part,
            "nominal_gap_mil": gap, "wc_min_mil": gap - tot, "wc_max_mil": gap + tot,
            "wc_total_tol_mil": tot, "rss_sum_sq_mil2": sq, "rss_tol_mil": rss,
            "rss_min_mil": gap - rss, "rss_max_mil": gap + rss,
            "wc_min_positive": bool(gap - tot >= 0), "rss_min_positive": bool(gap - rss >= 0),
        }

    def fn_render_thread(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cs = d.get("callouts")
        if type(cs) is not list or not (1 <= len(cs) <= 20):
            return u.inv(tid, "bad_value")
        tbl = {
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
        items = []
        seen = set()
        for c in cs:
            cid = u.str_id(c, 24)
            if cid is None or cid not in tbl or cid in seen:
                return u.inv(tid, "bad_value")
            seen.add(cid)
            items.append(cid)
        rows = []
        for cid in items:
            nom, tap, close, free = tbl[cid]
            csk = 2 * nom
            rows.append({
                "callout": cid,
                "tap_drill_um": tap, "tap_drill_mm_milli": tap,
                "tap_drill_in_1e4": u.div_he(tap * 50, 127),
                "close_um": close, "close_mm_milli": close,
                "close_in_1e4": u.div_he(close * 50, 127),
                "free_um": free, "free_mm_milli": free,
                "free_in_1e4": u.div_he(free * 50, 127),
                "csk_um": csk, "csk_mm_milli": csk,
                "csk_in_1e4": u.div_he(csk * 50, 127),
            })
        return {"task_id": tid, "status": "valid", "rows": rows, "count": len(rows)}

    RENDER_FNS = {
        "calibration-due-schedule": fn_render_cal,
        "cnc-feeds-speeds-check": fn_render_cnc,
        "fastener-torque-table": fn_render_bolt,
        "gdt-tolerance-stackup": fn_render_gdt,
        "iso-thread-tap-drill-table": fn_render_thread,
    }
    return RENDER_FNS


def _init_b1():
    def render_anodize(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_row")
        if "spec_id" not in d or d.get("spec_id") is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(d.get("spec_id"), 80) is None:
            return u.inv(tid, "bad_row")
        hdr = ("tank", "vol", "acid", "al", "target", "maxal", "strength")
        rows = []
        if "rows" in d:
            raw = d.get("rows")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_row")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                tank = u.str_id(item.get("tank"), 40)
                vals = [u.int_in(item.get(k), 0, 10000000) for k in hdr[1:]]
                if tank is None or any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                vol, acid, al, target, maxal, strength = vals
                if vol < 1 or target < 1 or maxal < 1 or strength < 1:
                    return u.inv(tid, "bad_row")
                rows.append((vol, acid, al, target, maxal, strength))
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
                vals = [u.csv_int(r[i], 0, 10000000) for i in range(1, 7)]
                if tank is None or any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                vol, acid, al, target, maxal, strength = vals
                if vol < 1 or target < 1 or maxal < 1 or strength < 1:
                    return u.inv(tid, "bad_row")
                rows.append((vol, acid, al, target, maxal, strength))
        else:
            return u.need(tid, ["rows"])
        if not rows:
            return u.inv(tid, "bad_row")
        res = []
        total_l = 0
        total_kg = 0
        viol = 0
        for vol, acid, al, target, maxal, strength in rows:
            deficit = target - acid
            if deficit < 0:
                deficit = 0
            add_l = u.div_he(vol * deficit, strength)
            add_kg = u.div_he(vol * deficit, 1000)
            excess = al - maxal
            if excess < 0:
                excess = 0
            al_kg = u.div_he(vol * excess, 1000)
            ok = al <= maxal
            if not ok:
                viol += 1
            total_l += add_l
            total_kg += add_kg
            res.append({"add_l": add_l, "add_kg": add_kg, "al_excess_kg": al_kg, "al_ok": ok})
        return {"task_id": tid, "status": "valid", "added_l": total_l, "added_kg": total_kg, "violations": viol, "rows": res}

    def render_oring(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_row")
        if "spec_id" not in d or d.get("spec_id") is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(d.get("spec_id"), 80) is None:
            return u.inv(tid, "bad_row")
        for k in ("dash", "service", "cs", "depth", "width", "swell"):
            if k not in d or d.get(k) is None:
                return u.need(tid, [k])
        if u.str_id(d.get("dash"), 20) is None:
            return u.inv(tid, "bad_row")
        service = d.get("service")
        if service != "static" and service != "dynamic":
            return u.inv(tid, "bad_row")
        cs = u.int_in(d.get("cs"), 1, 1000000)
        depth = u.int_in(d.get("depth"), 1, 1000000)
        width = u.int_in(d.get("width"), 1, 1000000)
        swell = u.int_in(d.get("swell"), 0, 1000)
        if cs is None or depth is None or width is None or swell is None:
            return u.inv(tid, "bad_row")
        sq = cs - depth
        sq_bp = -u.div_he(-sq * 10000, cs) if sq < 0 else u.div_he(sq * 10000, cs)
        lo, hi = (1500, 3000) if service == "static" else (1000, 2000)
        sq_ok = lo <= sq_bp <= hi
        swollen = cs + u.div_he(cs * swell, 100)
        fill_bp = u.div_he(swollen * swollen * 355 * 10000, 4 * 113 * depth * width)
        fill_ok = fill_bp <= 8500
        return {"task_id": tid, "status": "valid", "squeeze_bp": sq_bp, "fill_bp": fill_bp, "squeeze_ok": sq_ok, "fill_ok": fill_ok, "ok": sq_ok and fill_ok}

    def render_fai(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_row")
        if "spec_id" not in d or d.get("spec_id") is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(d.get("spec_id"), 80) is None:
            return u.inv(tid, "bad_row")
        if "balloons" not in d or d.get("balloons") is None:
            return u.need(tid, ["balloons"])
        if "rows" not in d or d.get("rows") is None:
            return u.need(tid, ["rows"])
        bl = d.get("balloons")
        rw = d.get("rows")
        if not isinstance(bl, list) or not isinstance(rw, list) or not bl or not rw:
            return u.inv(tid, "bad_row")
        bset = set()
        for b in bl:
            bi = u.int_in(b, 1, 1000000000)
            if bi is None or bi in bset:
                return u.inv(tid, "bad_row")
            bset.add(bi)
        rset = set()
        oot = uncal = missing = 0
        for it in rw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_row")
            b = u.int_in(it.get("b"), 1, 1000000000)
            lo = u.int_in(it.get("lo"), -1000000000, 1000000000)
            hi = u.int_in(it.get("hi"), -1000000000, 1000000000)
            if b is None or lo is None or hi is None or lo > hi or b in rset:
                return u.inv(tid, "bad_row")
            rset.add(b)
            if u.str_id(it.get("gage"), 40) is None:
                return u.inv(tid, "bad_row")
            cal = it.get("cal")
            if type(cal) is not bool:
                return u.inv(tid, "bad_row")
            act = it.get("act")
            if act is None:
                missing += 1
            else:
                ai = u.int_in(act, -1000000000, 1000000000)
                if ai is None:
                    return u.inv(tid, "bad_row")
                if ai < lo or ai > hi:
                    oot += 1
            if not cal:
                uncal += 1
        cov = bset == rset
        return {"task_id": tid, "status": "valid", "coverage_ok": cov, "oot_count": oot, "uncal_count": uncal, "missing_count": missing, "ok": cov and oot == 0 and uncal == 0 and missing == 0}

    def render_autoclave(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_row")
        if "spec_id" not in d or d.get("spec_id") is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(d.get("spec_id"), 80) is None:
            return u.inv(tid, "bad_row")
        hdr = ("run", "leak", "lag", "ramp", "dwell", "p", "lo", "hi", "rmin", "rmax", "dmin", "dmax")
        rows = []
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
                rows.append(tuple(vals))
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
                rows.append(tuple(vals))
        else:
            return u.need(tid, ["rows"])
        if not rows:
            return u.inv(tid, "bad_row")
        flags = []
        okc = 0
        for leak, lag, ramp, dwell, p, lo, hi, rmin, rmax, dmin, dmax in rows:
            er = ramp - lag
            ed = dwell - lag
            ok = leak <= 500 and rmin <= er <= rmax and dmin <= ed <= dmax and lo <= p <= hi
            flags.append(ok)
            if ok:
                okc += 1
        return {"task_id": tid, "status": "valid", "ok_count": okc, "fail_count": len(rows) - okc, "ok": okc == len(rows), "rows": flags}

    def render_aml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_row")
        if "spec_id" not in d or d.get("spec_id") is None:
            return u.need(tid, ["spec_id"])
        if u.str_id(d.get("spec_id"), 80) is None:
            return u.inv(tid, "bad_row")
        rows = []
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
                rows.append((ipn, mpn, st, q))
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
                rows.append((ipn, mpn, st, q))
        else:
            return u.need(tid, ["rows"])
        groups = {}
        for ipn, mpn, st, q in rows:
            g = groups.get(ipn)
            if g is None:
                g = [set(), 0, 0]
                groups[ipn] = g
            if q:
                g[0].add(mpn)
            if st == "NRND":
                g[1] += 1
            if st == "EOL":
                g[2] += 1
        zero = single = nr = eol = 0
        for g in groups.values():
            if len(g[0]) == 0:
                zero += 1
            if len(g[0]) <= 1:
                single += 1
            nr += g[1]
            eol += g[2]
        return {"task_id": tid, "status": "valid", "line_count": len(rows), "ipn_count": len(groups), "nrnd_count": nr, "eol_count": eol, "zero_alt_count": zero, "single_source_count": single, "risk": nr > 0 or eol > 0 or zero > 0}

    RENDER_FNS = {
        "mfg-anodize-bath-titration-log": render_anodize,
        "mfg-as568-oring-gland-calc": render_oring,
        "mfg-as9102-fai-balloon-tieout": render_fai,
        "mfg-autoclave-composite-cure-qa": render_autoclave,
        "mfg-avl-aml-single-source-qa": render_aml,
    }
    return RENDER_FNS


def _init_b2():
    def r_backflush(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            req = ("bom_qty", "made", "issued")
            missing = [k for k in req if k not in d or d.get(k) is None]
            if missing:
                return u.need(tid, missing)
            bq = u.int_in(d["bom_qty"], 0, 1000000000)
            made = u.int_in(d["made"], 0, 1000000000)
            issued = u.int_in(d["issued"], 0, 1000000000000)
            if bq is None or made is None or issued is None:
                return u.inv(tid, "bad_int")
            exp = bq * made
            delta = issued - exp
            scrap = delta if delta > 0 else 0
            return {"task_id": tid, "status": "valid", "expected": exp, "issued": issued, "delta": delta, "unrecorded_scrap": scrap}
        except Exception:
            return u.inv(tid, "malformed")

    def r_bearing(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            req = ("fr_n", "fa_n", "x_milli", "y_milli", "c_n", "rpm", "kind")
            missing = [k for k in req if k not in d or d.get(k) is None]
            if missing:
                return u.need(tid, missing)
            fr = u.int_in(d["fr_n"], 0, 1000000000)
            fa = u.int_in(d["fa_n"], 0, 1000000000)
            xm = u.int_in(d["x_milli"], 0, 1000000)
            ym = u.int_in(d["y_milli"], 0, 1000000)
            c = u.int_in(d["c_n"], 1, 1000000000000)
            rpm = u.int_in(d["rpm"], 1, 10000000)
            kind = d["kind"]
            if fr is None or fa is None or xm is None or ym is None or c is None or rpm is None:
                return u.inv(tid, "bad_int")
            if not isinstance(kind, str) or kind not in ("ball", "roller"):
                return u.inv(tid, "bad_kind")
            p_m = xm * fr + ym * fa
            if p_m <= 0:
                return u.inv(tid, "zero_load")

            def rcbrt(num, den):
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
                lhs = 8 * num
                rhs = den * ((2 * t + 1) ** 3)
                if lhs > rhs:
                    return t + 1
                if lhs < rhs:
                    return t
                return t if t % 2 == 0 else t + 1

            if kind == "ball":
                c3 = c * c * c
                l10_rev = u.div_he(10 ** 15 * c3, p_m ** 3)
                l10_h = u.div_he(10 ** 15 * c3, 60 * rpm * (p_m ** 3))
            else:
                c10 = c ** 10
                p10 = p_m ** 10
                l10_rev = rcbrt(10 ** 48 * c10, p10)
                l10_h = rcbrt(10 ** 48 * c10, (60 * rpm) ** 3 * p10)
            return {"task_id": tid, "status": "valid", "p_milli": p_m, "l10_rev": l10_rev, "l10h": l10_h}
        except Exception:
            return u.inv(tid, "malformed")

    def r_boiler(tid, d, u):
        try:
            from decimal import Decimal, localcontext, ROUND_HALF_EVEN
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            hdr = ("cl_b", "cl_m", "ph_m", "t_c", "alk", "ca", "tds", "ev_m", "target_coc")
            bnd = ((1, 10 ** 9), (1, 10 ** 9), (0, 14000), (-50, 200), (1, 10 ** 9), (1, 10 ** 9), (1, 10 ** 9), (0, 10 ** 12), (1001, 10 ** 9))
            vals = None
            if "readings_csv" in d and d.get("readings_csv") is not None:
                raw = d.get("readings_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_csv")
                rows = u.parse_csv(raw, hdr, max_rows=50)
                if rows is None or not isinstance(rows, list):
                    return u.inv(tid, "bad_csv")
                if len(rows) > 0 and isinstance(rows[0], list) and tuple(str(x) for x in rows[0]) == hdr:
                    rows = rows[1:]
                if len(rows) != 1 or not isinstance(rows[0], list) or len(rows[0]) != 9:
                    return u.inv(tid, "bad_csv")
                vals = []
                for i in range(9):
                    v = u.csv_int(rows[0][i], bnd[i][0], bnd[i][1])
                    if v is None:
                        return u.inv(tid, "bad_csv_int")
                    vals.append(v)
            elif "readings" in d and d.get("readings") is not None:
                rec = d.get("readings")
                if isinstance(rec, list):
                    if len(rec) != 1:
                        return u.inv(tid, "bad_readings")
                    rec = rec[0]
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_readings")
                miss = [k for k in hdr if k not in rec or rec.get(k) is None]
                if miss:
                    return u.need(tid, miss)
                vals = []
                for i, k in enumerate(hdr):
                    v = u.int_in(rec.get(k), bnd[i][0], bnd[i][1])
                    if v is None:
                        return u.inv(tid, "bad_int")
                    vals.append(v)
            elif all(k in d for k in hdr):
                vals = []
                for i, k in enumerate(hdr):
                    v = u.int_in(d.get(k), bnd[i][0], bnd[i][1])
                    if v is None:
                        return u.inv(tid, "bad_int")
                    vals.append(v)
            else:
                return u.need(tid, ["readings", "readings_csv"])
            cl_b, cl_m, ph_m, t_c, alk, ca, tds, ev_m, target_coc = vals
            if cl_b <= cl_m:
                return u.inv(tid, "bad_coc")
            coc = u.div_he(cl_b * 1000, cl_m)
            if coc <= 1000 or target_coc <= 1000:
                return u.inv(tid, "bad_coc")
            bd = u.div_he(ev_m * 1000, coc - 1000)
            tbd = u.div_he(ev_m * 1000, target_coc - 1000)
            sav = bd - tbd
            with localcontext() as ctx:
                ctx.prec = 50
                a_term = (Decimal(tds).log10() - Decimal(1)) / Decimal(10)
                b_term = Decimal("-13.12") * (Decimal(t_c) + Decimal("273.15")).log10() + Decimal("34.55")
                c_term = Decimal(ca).log10() - Decimal("0.4")
                d_term = Decimal(alk).log10()
                phs = Decimal("9.3") + a_term + b_term - c_term - d_term
                lsi = Decimal(ph_m) / Decimal(1000) - phs
                lsi_m = int((lsi * Decimal(1000)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
                phs_m = int((phs * Decimal(1000)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
            return {"task_id": tid, "status": "valid", "coc_milli": coc, "lsi_milli": lsi_m, "phs_milli": phs_m, "blowdown_milli": bd, "target_blowdown_milli": tbd, "savings_milli": sav}
        except Exception:
            return u.inv(tid, "malformed")

    def r_bom(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            hdr = ("ref", "bom", "dnp", "cpl")
            recs = None
            if "items_csv" in d and d.get("items_csv") is not None:
                raw = d.get("items_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_csv")
                rows = u.parse_csv(raw, hdr, max_rows=200)
                if rows is None or not isinstance(rows, list) or len(rows) == 0 or len(rows) > 200:
                    return u.inv(tid, "bad_csv")
                if isinstance(rows[0], list) and tuple(str(x) for x in rows[0]) == hdr:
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
                    miss = [k for k in hdr if k not in row or row.get(k) is None]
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
            bij = len(missing) == 0 and len(extra) == 0 and len(dup) == 0
            return {"task_id": tid, "status": "valid", "bijection": bij, "bom_active": len(active), "cpl_placed": len(placed), "missing_in_cpl": missing, "extra_in_cpl": extra, "duplicates": sorted(dup)}
        except Exception:
            return u.inv(tid, "malformed")

    def r_cost(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_payload")
            req = ("mat", "qty", "scrap_bp", "setup", "batch", "lmin", "lrate", "mmin", "mrate")
            missing = [k for k in req if k not in d or d.get(k) is None]
            if missing:
                return u.need(tid, missing)
            mat = u.int_in(d["mat"], 0, 10 ** 12)
            qty = u.int_in(d["qty"], 0, 10 ** 9)
            sb = u.int_in(d["scrap_bp"], 0, 100000)
            setup = u.int_in(d["setup"], 0, 10 ** 15)
            batch = u.int_in(d["batch"], 1, 10 ** 9)
            lmin = u.int_in(d["lmin"], 0, 10 ** 12)
            lrate = u.int_in(d["lrate"], 0, 10 ** 12)
            mmin = u.int_in(d["mmin"], 0, 10 ** 12)
            mrate = u.int_in(d["mrate"], 0, 10 ** 12)
            if mat is None or qty is None or sb is None or setup is None or batch is None or lmin is None or lrate is None or mmin is None or mrate is None:
                return u.inv(tid, "bad_int")
            mat_c = u.div_he(mat * qty * (10000 + sb), 10000)
            setup_c = u.div_he(setup, batch)
            labor_c = u.div_he(lmin * lrate, 60)
            mach_c = u.div_he(mmin * mrate, 60)
            total = mat_c + setup_c + labor_c + mach_c
            return {"task_id": tid, "status": "valid", "material_cents": mat_c, "setup_cents": setup_c, "labor_cents": labor_c, "machine_cents": mach_c, "total_cents": total}
        except Exception:
            return u.inv(tid, "malformed")

    RENDER_FNS = {
        "mfg-backflush-floor-stock-audit": r_backflush,
        "mfg-bearing-l10h-fatigue-life": r_bearing,
        "mfg-boiler-cooling-lsi-cycles": r_boiler,
        "mfg-bom-cpl-dnp-bijection-qa": r_bom,
        "mfg-bom-std-cost-absorption": r_cost,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_c0(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "lot_size" not in d:
            missing.append("lot_size")
        if "aql" not in d:
            missing.append("aql")
        if missing:
            return u.need(tid, sorted(missing))
        lot = u.int_in(d.get("lot_size"), 2, 100000000)
        aql = u.str_id(d.get("aql"), 16)
        if lot is None or aql is None:
            return u.inv(tid, "bad_field_type")
        table = {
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
        row = table.get(aql)
        if row is None:
            return u.inv(tid, "bad_aql")
        breaks = (90, 150, 280, 500, 1200, 3200, 10000, 35000, 100000000)
        idx = 0
        while idx < len(breaks) - 1 and lot > breaks[idx]:
            idx += 1
        return {"task_id": tid, "status": "valid", "sample_size": row[idx], "accept": 0, "reject_defects": 1, "verdict": "zero_defects_required"}

    def fn_render_cable(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "leakage_ceiling_ua" not in d:
            missing.append("leakage_ceiling_ua")
        if "rows" not in d and "rows_csv" not in d:
            missing.append("rows")
        if missing:
            return u.need(tid, sorted(missing))
        ceiling = u.int_in(d.get("leakage_ceiling_ua"), 1, 100000000)
        if ceiling is None:
            return u.inv(tid, "bad_ceiling")
        rows = []
        if "rows" in d:
            raw = d.get("rows")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_rows")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                s = u.str_id(item.get("serial"), 80)
                op = u.int_in(item.get("opens"), 0, 100000000)
                sh = u.int_in(item.get("shorts"), 0, 100000000)
                lk = u.int_in(item.get("leakage_ua"), 0, 100000000)
                ir = u.int_in(item.get("ir_mohm"), 0, 100000000)
                if s is None or op is None or sh is None or lk is None or ir is None:
                    return u.inv(tid, "bad_row")
                rows.append((s, op, sh, lk, ir))
        else:
            csvraw = d.get("rows_csv")
            if not isinstance(csvraw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(csvraw, ("serial", "opens", "shorts", "leakage_ua", "ir_mohm"), 50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) < 5:
                    return u.inv(tid, "bad_csv_row")
                s = u.str_id(row[0], 80)
                op = u.csv_int(row[1], 0, 100000000)
                sh = u.csv_int(row[2], 0, 100000000)
                lk = u.csv_int(row[3], 0, 100000000)
                ir = u.csv_int(row[4], 0, 100000000)
                if s is None or op is None or sh is None or lk is None or ir is None:
                    return u.inv(tid, "bad_csv_row")
                rows.append((s, op, sh, lk, ir))
        seen = set()
        for r in rows:
            if r[0] in seen:
                return u.inv(tid, "duplicate_serial")
            seen.add(r[0])
        log = []
        failed = []
        for s, op, sh, lk, ir in rows:
            good = op == 0 and sh == 0 and lk <= ceiling and ir >= 100
            log.append(s + (":pass" if good else ":fail"))
            if not good:
                failed.append(s)
        return {"task_id": tid, "status": "valid", "serial_count": len(rows), "overall": "pass" if not failed else "fail", "failed_serials": sorted(failed), "serial_log": log}

    def fn_render_chvorinov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("casting_volume_cm3", "casting_area_cm2", "shrinkage_pct", "riser_volume_cm3", "riser_area_cm2")
        missing = sorted([k for k in names if k not in d])
        if missing:
            return u.need(tid, missing)
        vc = u.int_in(d.get("casting_volume_cm3"), 1, 1000000000)
        ac = u.int_in(d.get("casting_area_cm2"), 1, 1000000000)
        sh = u.int_in(d.get("shrinkage_pct"), 0, 100)
        vr = u.int_in(d.get("riser_volume_cm3"), 1, 1000000000)
        ar = u.int_in(d.get("riser_area_cm2"), 1, 1000000000)
        if vc is None or ac is None or sh is None or vr is None or ar is None:
            return u.inv(tid, "bad_field")
        modulus_ok = 5 * vr * ac >= 6 * vc * ar
        feed_need = (vc * sh + 99) // 100
        feed_ok = vr >= feed_need
        verdict = "pass" if modulus_ok and feed_ok else "fail"
        return {"task_id": tid, "status": "valid", "modulus_ok": modulus_ok, "feed_ok": feed_ok, "required_feed_cm3": feed_need, "verdict": verdict}

    def fn_render_chiller(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "clean_approach_f" not in d:
            missing.append("clean_approach_f")
        if "rows" not in d and "rows_csv" not in d:
            missing.append("rows")
        if missing:
            return u.need(tid, sorted(missing))
        base = u.int_in(d.get("clean_approach_f"), 0, 1000)
        if base is None:
            return u.inv(tid, "bad_baseline")
        rows = []
        if "rows" in d:
            raw = d.get("rows")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_rows")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                ts = u.str_id(item.get("timestamp"), 80)
                tons = u.int_in(item.get("tons"), 1, 1000000)
                kw = u.int_in(item.get("kw"), 1, 1000000)
                ev = u.int_in(item.get("evap_f"), -100, 300)
                cd = u.int_in(item.get("cond_f"), -100, 500)
                if ts is None or tons is None or kw is None or ev is None or cd is None or cd <= ev:
                    return u.inv(tid, "bad_row")
                rows.append((ts, tons, kw, ev, cd))
        else:
            csvraw = d.get("rows_csv")
            if not isinstance(csvraw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(csvraw, ("timestamp", "tons", "kw", "evap_f", "cond_f"), 50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) < 5:
                    return u.inv(tid, "bad_csv_row")
                ts = u.str_id(row[0], 80)
                tons = u.csv_int(row[1], 1, 1000000)
                kw = u.csv_int(row[2], 1, 1000000)
                ev = u.csv_int(row[3], -100, 300)
                cd = u.csv_int(row[4], -100, 500)
                if ts is None or tons is None or kw is None or ev is None or cd is None or cd <= ev:
                    return u.inv(tid, "bad_csv_row")
                rows.append((ts, tons, kw, ev, cd))
        out_rows = []
        sum_cop = 0
        sum_kwt = 0
        max_app = -1000000
        fouling = 0
        for ts, tons, kw, ev, cd in rows:
            app = cd - ev
            cop = u.div_he(tons * 12000 * 100, kw * 3412)
            kwt = u.div_he(kw * 100, tons)
            bad = app > base + 3
            if bad:
                fouling += 1
            sum_cop += cop
            sum_kwt += kwt
            if app > max_app:
                max_app = app
            out_rows.append({"timestamp": ts, "approach_f": app, "cop_x100": cop, "kwton_x100": kwt, "fouling": bad})
        n = len(rows)
        return {"task_id": tid, "status": "valid", "row_count": n, "cop_x100_avg": u.div_he(sum_cop, n), "kwton_x100_avg": u.div_he(sum_kwt, n), "max_approach_f": max_app, "fouling_count": fouling, "rows": out_rows, "verdict": "evaluated"}

    def fn_render_circlip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("ring_type", "shaft_dia_mm", "groove_dia_um", "groove_width_um", "chamfer_um", "thrust_n")
        missing = sorted([k for k in names if k not in d])
        if missing:
            return u.need(tid, missing)
        rt = u.str_id(d.get("ring_type"), 16)
        dia = u.int_in(d.get("shaft_dia_mm"), 1, 1000)
        gd = u.int_in(d.get("groove_dia_um"), 1, 1000000)
        gw = u.int_in(d.get("groove_width_um"), 1, 100000)
        ch = u.int_in(d.get("chamfer_um"), 0, 100000)
        th = u.int_in(d.get("thrust_n"), 1, 1000000000)
        if rt is None or dia is None or gd is None or gw is None or ch is None or th is None:
            return u.inv(tid, "bad_field")
        if rt not in ("din471", "din472"):
            return u.inv(tid, "bad_ring_type")
        cat = {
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
        lim = cat.get((rt, dia))
        if lim is None:
            return u.inv(tid, "unknown_catalog_size")
        dims_ok = lim[0] <= gd <= lim[1] and lim[2] <= gw <= lim[3] and ch <= lim[4]
        area = u.div_he(355 * gd * gw, 113 * 1000000)
        cap = area * 200
        sf = u.div_he(cap * 100, th)
        shear_ok = sf >= 150
        return {"task_id": tid, "status": "valid", "dims_ok": dims_ok, "shear_sf_x100": sf, "shear_ok": shear_ok, "verdict": "pass" if dims_ok and shear_ok else "fail"}

    RENDER_FNS = {
        "mfg-c0-zero-accept-sampling": fn_render_c0,
        "mfg-cable-hipot-continuity-qa": fn_render_cable,
        "mfg-casting-chvorinov-riser-calc": fn_render_chvorinov,
        "mfg-chiller-kwton-approach-qa": fn_render_chiller,
        "mfg-circlip-groove-thrust-qa": fn_render_circlip,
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
