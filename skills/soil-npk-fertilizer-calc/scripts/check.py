#!/usr/bin/env python3
"""Clean-room independent verifier for soil-npk-fertilizer-calc."""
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
  "onet-21937-prepare-colored-drawings-landscape-interior": "onet-21937-prepare-colored-drawings-landscape-interior",
  "onet-21941-calculate-heat-loss-gain-buildings": "onet-21941-calculate-heat-loss-gain-buildings",
  "onet-21942-prepare-cost-estimates-contracts-bidding": "onet-21942-prepare-cost-estimates-contracts-bidding",
  "onet-21944-review-rough-sketches-drawings-specifications": "onet-21944-review-rough-sketches-drawings-specifications",
  "onet-21948-review-completed-construction-drawings-cost": "onet-21948-review-completed-construction-drawings-cost",
  "onet-21949-examine-electronic-schematics-supporting-document": "onet-21949-examine-electronic-schematics-supporting-document",
  "onet-21951-draft-detail-assembly-drawings-design": "onet-21951-draft-detail-assembly-drawings-design",
  "onet-21963-compare-logic-element-configuration-display": "onet-21963-compare-logic-element-configuration-display",
  "onet-21965-review-blueprints-customer-requirements-consult": "onet-21965-review-blueprints-customer-requirements-consult",
  "onet-21969-write-technical-reports-draw-charts": "onet-21969-write-technical-reports-draw-charts",
  "onet-21972-prepare-interpret-specifications-calculating-weig": "onet-21972-prepare-interpret-specifications-calculating-weig",
  "onet-24018-create-bills": "onet-24018-create-bills",
  "onet-3517-compile-data-required-map-preparation": "onet-3517-compile-data-required-map-preparation",
  "onet-3519-map-content-layout-well-production": "onet-3519-map-content-layout-well-production",
  "onet-3524-prepare-alter-trace-maps-charts": "onet-3524-prepare-alter-trace-maps-charts",
  "onet-3526-study-legal-records-establish-boundaries": "onet-3526-study-legal-records-establish-boundaries",
  "ops-omni-interview-qna-pair-map": "ops-omni-interview-qna-pair-map",
  "ops-omni-lecture-keyterm-glossary": "ops-omni-lecture-keyterm-glossary",
  "ops-omni-meeting-diarize-repair": "ops-omni-meeting-diarize-repair",
  "soil-npk-fertilizer-calc": "soil-npk-fertilizer-calc"
}
REQ_FIELDS = {
  "onet-21937-prepare-colored-drawings-landscape-interior": [
    "sheets",
    "colored",
    "palette_n"
  ],
  "onet-21941-calculate-heat-loss-gain-buildings": [
    "area_sf",
    "delta_f",
    "u_x1000"
  ],
  "onet-21942-prepare-cost-estimates-contracts-bidding": [
    "mat_usd",
    "lab_usd",
    "cont_bps",
    "ohp_bps"
  ],
  "onet-21944-review-rough-sketches-drawings-specifications": [
    "sketches",
    "dims_ok",
    "spec_ok"
  ],
  "onet-21948-review-completed-construction-drawings-cost": [
    "est_usd",
    "cap_usd",
    "code_errs"
  ],
  "onet-21949-examine-electronic-schematics-supporting-document": [
    "v_mv",
    "r_ohm",
    "max_mw"
  ],
  "onet-21951-draft-detail-assembly-drawings-design": [
    "parts",
    "placed",
    "drc_errs"
  ],
  "onet-21963-compare-logic-element-configuration-display": [
    "gates",
    "matched",
    "fanout_max"
  ],
  "onet-21965-review-blueprints-customer-requirements-consult": [
    "reqs",
    "met_cnt",
    "rfi_open"
  ],
  "onet-21969-write-technical-reports-draw-charts": [
    "series_n",
    "pts_each",
    "tables_n"
  ],
  "onet-21972-prepare-interpret-specifications-calculating-weig": [
    "load_kn",
    "area_mm2",
    "yield_mpa"
  ],
  "onet-24018-create-bills": [
    "assy_qty",
    "unit_c",
    "scrap_bps"
  ],
  "onet-3517-compile-data-required-map-preparation": [
    "layers",
    "georef_ok",
    "attr_ok"
  ],
  "onet-3519-map-content-layout-well-production": [
    "ground_m",
    "scale_den",
    "sheet_mm"
  ],
  "onet-3524-prepare-alter-trace-maps-charts": [
    "contours",
    "traced",
    "edits"
  ],
  "onet-3526-study-legal-records-establish-boundaries": [
    "deed_m2",
    "survey_m2",
    "tol_bps"
  ],
  "ops-omni-interview-qna-pair-map": [
    "transcript"
  ],
  "ops-omni-lecture-keyterm-glossary": [
    "syllabus",
    "transcript"
  ],
  "ops-omni-meeting-diarize-repair": [
    "roster",
    "turns"
  ],
  "soil-npk-fertilizer-calc": [
    "acres",
    "n_rate",
    "p_rate",
    "k_rate",
    "npk_grade",
    "bag_lb"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21937-prepare-colored-drawings-landscape-interior": [
    "colored",
    "palette_n",
    "sheets"
  ],
  "onet-21941-calculate-heat-loss-gain-buildings": [
    "area_sf",
    "delta_f",
    "u_x1000"
  ],
  "onet-21942-prepare-cost-estimates-contracts-bidding": [
    "cont_bps",
    "lab_usd",
    "mat_usd",
    "ohp_bps"
  ],
  "onet-21944-review-rough-sketches-drawings-specifications": [
    "dims_ok",
    "sketches",
    "spec_ok"
  ],
  "onet-21948-review-completed-construction-drawings-cost": [
    "cap_usd",
    "code_errs",
    "est_usd"
  ],
  "onet-21949-examine-electronic-schematics-supporting-document": [
    "max_mw",
    "r_ohm",
    "v_mv"
  ],
  "onet-21951-draft-detail-assembly-drawings-design": [
    "drc_errs",
    "parts",
    "placed"
  ],
  "onet-21963-compare-logic-element-configuration-display": [
    "fanout_max",
    "gates",
    "matched"
  ],
  "onet-21965-review-blueprints-customer-requirements-consult": [
    "met_cnt",
    "reqs",
    "rfi_open"
  ],
  "onet-21969-write-technical-reports-draw-charts": [
    "pts_each",
    "series_n",
    "tables_n"
  ],
  "onet-21972-prepare-interpret-specifications-calculating-weig": [
    "area_mm2",
    "load_kn",
    "yield_mpa"
  ],
  "onet-24018-create-bills": [
    "assy_qty",
    "scrap_bps",
    "unit_c"
  ],
  "onet-3517-compile-data-required-map-preparation": [
    "attr_ok",
    "georef_ok",
    "layers"
  ],
  "onet-3519-map-content-layout-well-production": [
    "ground_m",
    "scale_den",
    "sheet_mm"
  ],
  "onet-3524-prepare-alter-trace-maps-charts": [
    "contours",
    "edits",
    "traced"
  ],
  "onet-3526-study-legal-records-establish-boundaries": [
    "deed_m2",
    "survey_m2",
    "tol_bps"
  ],
  "ops-omni-interview-qna-pair-map": [
    "transcript"
  ],
  "ops-omni-lecture-keyterm-glossary": [
    "syllabus",
    "transcript"
  ],
  "ops-omni-meeting-diarize-repair": [
    "roster",
    "turns"
  ],
  "soil-npk-fertilizer-calc": [
    "acres",
    "n_rate",
    "p_rate",
    "k_rate",
    "npk_grade",
    "bag_lb"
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

    def fn_check_soil_npk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        acr = u.int_in(d["acres"], 1, 10000)
        tn = u.int_in(d["n_rate"], 5, 400)
        tp = u.int_in(d["p_rate"], 0, 400)
        tk = u.int_in(d["k_rate"], 0, 400)
        bw = u.int_in(d["bag_lb"], 20, 2000)
        g_raw = u.str_id(d["npk_grade"], 16)
        if any(v is None for v in (acr, tn, tp, tk, bw)) or g_raw is None:
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in g_raw.split("-")]
        if len(segs) != 3 or not all(u.digits(s) for s in segs):
            return u.inv(tid, "bad_input")
        gn, gp, gk = int(segs[0]), int(segs[1]), int(segs[2])
        if gn < 1 or gn > 82 or gp < 0 or gp > 60 or gk < 0 or gk > 62 or (gn + gp + gk) > 100:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            q, r = divmod(num, den)
            return q + (1 if (r * 2 > den or (r * 2 == den and (q & 1) == 1)) else 0)
        need_n = acr * tn
        fert = rhe(need_n * 100, gn)
        app_p = rhe(fert * gp, 100)
        app_k = rhe(fert * gk, 100)
        def_p = max(0, acr * tp - app_p)
        def_k = max(0, acr * tk - app_k)
        q, r = divmod(fert, bw)
        n_bag = q + (1 if r > 0 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "total_n_lb": need_n,
            "fert_lb": fert,
            "p2o5_applied_lb": app_p,
            "k2o_applied_lb": app_k,
            "p2o5_deficit_lb": def_p,
            "k2o_deficit_lb": def_k,
            "bags_needed": n_bag,
            "npk_balanced": (def_p == 0) and (def_k == 0),
        }

    def fn_check_color_draw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sht_n = u.int_in(d["sheets"], 1, 500)
        rnd_n = u.int_in(d["colored"], 0, 500)
        pal_n = u.int_in(d["palette_n"], 1, 64)
        if any(v is None for v in (sht_n, rnd_n, pal_n)) or rnd_n > sht_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        left = sht_n - rnd_n
        dbps = rhe(rnd_n * 10000, sht_n)
        ok_c = (left == 0) and (pal_n <= 12)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_sheets": left,
            "done_bps": dbps,
            "client_ready": ok_c,
        }

    def fn_check_heat_load(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sqf = u.int_in(d["area_sf"], 100, 500000)
        dt_f = u.int_in(d["delta_f"], 5, 120)
        u_val = u.int_in(d["u_x1000"], 20, 1200)
        if any(v is None for v in (sqf, dt_f, u_val)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        q_btu = rhe(sqf * dt_f * u_val, 1000)
        tn = rhe(q_btu * 10, 12000)
        kw = rhe(q_btu * 10, 3412)
        return {
            "task_id": tid,
            "status": "valid",
            "load_btuh": q_btu,
            "tons_x10": tn,
            "kw_x10": kw,
        }

    def fn_check_bid_est(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mat_u = u.int_in(d["mat_usd"], 100, 100000000)
        lab_u = u.int_in(d["lab_usd"], 100, 100000000)
        cnt_b = u.int_in(d["cont_bps"], 0, 3000)
        oh_b = u.int_in(d["ohp_bps"], 0, 3500)
        if any(v is None for v in (mat_u, lab_u, cnt_b, oh_b)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        base = mat_u + lab_u
        c_u = rhe(base * cnt_b, 10000)
        o_u = rhe((base + c_u) * oh_b, 10000)
        tot = base + c_u + o_u
        return {
            "task_id": tid,
            "status": "valid",
            "direct_usd": base,
            "contingency_usd": c_u,
            "ohp_usd": o_u,
            "total_bid_usd": tot,
        }

    def fn_check_sketch_rev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        skt_n = u.int_in(d["sketches"], 1, 5000)
        dim_n = u.int_in(d["dims_ok"], 0, 5000)
        spc_n = u.int_in(d["spec_ok"], 0, 5000)
        if any(v is None for v in (skt_n, dim_n, spc_n)) or dim_n > skt_n or spc_n > skt_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        dg = skt_n - dim_n
        sg = skt_n - spc_n
        lo = dim_n if dim_n < spc_n else spc_n
        rbps = rhe(lo * 10000, skt_n)
        ok_s = (dg == 0) and (sg == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "dim_gaps": dg,
            "spec_gaps": sg,
            "ready_bps": rbps,
            "sketch_approved": ok_s,
        }

    CHECK_FNS = {
        "soil-npk-fertilizer-calc": fn_check_soil_npk,
        "onet-21937-prepare-colored-drawings-landscape-interior": fn_check_color_draw,
        "onet-21941-calculate-heat-loss-gain-buildings": fn_check_heat_load,
        "onet-21942-prepare-cost-estimates-contracts-bidding": fn_check_bid_est,
        "onet-21944-review-rough-sketches-drawings-specifications": fn_check_sketch_rev,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_cd_review(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        est_u = u.int_in(d["est_usd"], 1000, 500000000)
        cap_u = u.int_in(d["cap_usd"], 1000, 500000000)
        err_n = u.int_in(d["code_errs"], 0, 5000)
        if any(v is None for v in (est_u, cap_u, err_n)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        ov = est_u - cap_u if est_u > cap_u else 0
        rbps = rhe(est_u * 10000, cap_u)
        ok_p = (ov == 0) and (err_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "over_cap_usd": ov,
            "est_to_cap_bps": rbps,
            "permit_ready": ok_p,
        }

    def fn_check_elec_schem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        volt = u.int_in(d["v_mv"], 1000, 48000)
        res = u.int_in(d["r_ohm"], 10, 1000000)
        p_lim = u.int_in(d["max_mw"], 10, 50000)
        if any(v is None for v in (volt, res, p_lim)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        cur = rhe(volt * 1000, res)
        pwr = rhe(volt * volt, res * 1000)
        ok_d = (2 * pwr) <= p_lim
        return {
            "task_id": tid,
            "status": "valid",
            "current_ua": cur,
            "power_mw": pwr,
            "derated_ok": ok_d,
        }

    def fn_check_pcb_draft(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        prt_n = u.int_in(d["parts"], 1, 50000)
        plc_n = u.int_in(d["placed"], 0, 50000)
        drc_n = u.int_in(d["drc_errs"], 0, 50000)
        if any(v is None for v in (prt_n, plc_n, drc_n)) or plc_n > prt_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        left = prt_n - plc_n
        pbps = rhe(plc_n * 10000, prt_n)
        ok_g = (left == 0) and (drc_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "unplaced_parts": left,
            "placed_bps": pbps,
            "gerber_ready": ok_g,
        }

    def fn_check_logic_cfg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        gat_n = u.int_in(d["gates"], 1, 500000)
        mat_n = u.int_in(d["matched"], 0, 500000)
        fan_m = u.int_in(d["fanout_max"], 1, 64)
        if any(v is None for v in (gat_n, mat_n, fan_m)) or mat_n > gat_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        diff = gat_n - mat_n
        mbps = rhe(mat_n * 10000, gat_n)
        ok_l = (diff == 0) and (fan_m <= 16)
        return {
            "task_id": tid,
            "status": "valid",
            "mismatch_gates": diff,
            "match_bps": mbps,
            "logic_pass": ok_l,
        }

    def fn_check_bp_reqs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        req_n = u.int_in(d["reqs"], 1, 5000)
        met_n = u.int_in(d["met_cnt"], 0, 5000)
        rfi_n = u.int_in(d["rfi_open"], 0, 5000)
        if any(v is None for v in (req_n, met_n, rfi_n)) or met_n > req_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        rem = req_n - met_n
        mbps = rhe(met_n * 10000, req_n)
        ok_b = (rem == 0) and (rfi_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "unmet_reqs": rem,
            "met_bps": mbps,
            "build_cleared": ok_b,
        }

    CHECK_FNS = {
        "onet-21948-review-completed-construction-drawings-cost": fn_check_cd_review,
        "onet-21949-examine-electronic-schematics-supporting-document": fn_check_elec_schem,
        "onet-21951-draft-detail-assembly-drawings-design": fn_check_pcb_draft,
        "onet-21963-compare-logic-element-configuration-display": fn_check_logic_cfg,
        "onet-21965-review-blueprints-customer-requirements-consult": fn_check_bp_reqs,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_tech_chart(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ser_n = u.int_in(d["series_n"], 1, 200)
        pt_n = u.int_in(d["pts_each"], 2, 10000)
        tbl_n = u.int_in(d["tables_n"], 0, 200)
        if any(v is None for v in (ser_n, pt_n, tbl_n)):
            return u.inv(tid, "bad_input")
        all_p = ser_n * pt_n
        pgs = (ser_n + tbl_n + 1) >> 1
        is_hi = all_p > 5000
        return {
            "task_id": tid,
            "status": "valid",
            "total_points": all_p,
            "est_pages": pgs,
            "high_density": is_hi,
        }

    def fn_check_stress_spec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        f_kn = u.int_in(d["load_kn"], 1, 1000000)
        a_mm = u.int_in(d["area_mm2"], 1, 1000000)
        sy_m = u.int_in(d["yield_mpa"], 50, 2000)
        if any(v is None for v in (f_kn, a_mm, sy_m)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        sig = rhe(f_kn * 1000, a_mm)
        sf = rhe(sy_m * 100, sig) if sig > 0 else 99999
        return {
            "task_id": tid,
            "status": "valid",
            "stress_mpa": sig,
            "safety_x100": sf,
            "factor_ok": sf >= 150,
        }

    def fn_check_bom_create(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        qty_a = u.int_in(d["assy_qty"], 1, 50000)
        cst_u = u.int_in(d["unit_c"], 1, 10000000)
        scr_b = u.int_in(d["scrap_bps"], 0, 2500)
        if any(v is None for v in (qty_a, cst_u, scr_b)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        tot_q = rhe(qty_a * (10000 + scr_b), 10000)
        cost = tot_q * cst_u
        extra = tot_q - qty_a
        return {
            "task_id": tid,
            "status": "valid",
            "gross_qty": tot_q,
            "scrap_qty": extra,
            "bom_cents": cost,
        }

    def fn_check_map_compile(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        lay_n = u.int_in(d["layers"], 1, 500)
        geo_n = u.int_in(d["georef_ok"], 0, 500)
        atr_n = u.int_in(d["attr_ok"], 0, 500)
        if any(v is None for v in (lay_n, geo_n, atr_n)) or geo_n > lay_n or atr_n > lay_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        mg = lay_n - geo_n
        ma = lay_n - atr_n
        lo = geo_n if geo_n <= atr_n else atr_n
        rbps = rhe(lo * 10000, lay_n)
        ok_m = (mg == 0) and (ma == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_georef": mg,
            "missing_attr": ma,
            "ready_bps": rbps,
            "map_ready": ok_m,
        }

    def fn_check_map_scale(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        gnd_m = u.int_in(d["ground_m"], 10, 10000000)
        scl_d = u.int_in(d["scale_den"], 100, 1000000)
        sht_m = u.int_in(d["sheet_mm"], 100, 2000)
        if any(v is None for v in (gnd_m, scl_d, sht_m)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        span = rhe(gnd_m * 1000, scl_d)
        rem = sht_m - span
        ok_f = rem >= 0
        return {
            "task_id": tid,
            "status": "valid",
            "map_span_mm": span,
            "margin_mm": rem,
            "fits_sheet": ok_f,
        }

    CHECK_FNS = {
        "onet-21969-write-technical-reports-draw-charts": fn_check_tech_chart,
        "onet-21972-prepare-interpret-specifications-calculating-weig": fn_check_stress_spec,
        "onet-24018-create-bills": fn_check_bom_create,
        "onet-3517-compile-data-required-map-preparation": fn_check_map_compile,
        "onet-3519-map-content-layout-well-production": fn_check_map_scale,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_trace_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt_n = u.int_in(d["contours"], 1, 100000)
        trc_n = u.int_in(d["traced"], 0, 100000)
        edt_n = u.int_in(d["edits"], 0, 100000)
        if any(v is None for v in (cnt_n, trc_n, edt_n)) or trc_n > cnt_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        rem = cnt_n - trc_n
        pbps = rhe(trc_n * 10000, cnt_n)
        return {
            "task_id": tid,
            "status": "valid",
            "untraced": rem,
            "progress_bps": pbps,
            "trace_complete": rem == 0,
            "edit_count": edt_n,
        }

    def fn_check_parcel_bnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ded_a = u.int_in(d["deed_m2"], 10, 100000000)
        srv_a = u.int_in(d["survey_m2"], 10, 100000000)
        tol_b = u.int_in(d["tol_bps"], 10, 500)
        if any(v is None for v in (ded_a, srv_a, tol_b)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        delta = srv_a - ded_a
        mag = -delta if delta < 0 else delta
        dbps = rhe(mag * 10000, ded_a)
        ok_b = dbps <= tol_b
        return {
            "task_id": tid,
            "status": "valid",
            "area_diff_m2": delta,
            "drift_bps": dbps,
            "boundary_ok": ok_b,
        }

    def fn_check_qna_pair(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["transcript"]
        if type(txt) is not str or len(txt) > 2000 or not txt.isascii() or "\n" in txt or "\r" in txt or any(ord(c) < 32 or ord(c) == 127 for c in txt):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.strip().split(";") if x.strip()]
        if not (1 <= len(items) <= 30):
            return u.inv(tid, "bad_input")
        ids_seen = set()
        got_ans = 0
        got_qt = 0
        open_q = []
        for it in items:
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            q_id, t_ask, t_ans, q_str = cols
            if not q_id or q_id in ids_seen or not u.digits(t_ask) or len(t_ask) > 6 or not q_str:
                return u.inv(tid, "bad_input")
            a_sec = int(t_ask)
            if a_sec > 86400:
                return u.inv(tid, "bad_input")
            ids_seen.add(q_id)
            if t_ans == "-":
                if q_str != "-":
                    return u.inv(tid, "bad_input")
                open_q.append(q_id)
            else:
                if not u.digits(t_ans) or len(t_ans) > 6:
                    return u.inv(tid, "bad_input")
                r_sec = int(t_ans)
                if r_sec < a_sec or r_sec > 86400:
                    return u.inv(tid, "bad_input")
                got_ans += 1
                if q_str != "-":
                    got_qt += 1
        tot = len(items)
        q, rem = divmod(got_qt * 10000, tot)
        qbps = q + (1 if (rem * 2 > tot or (rem * 2 == tot and (q & 1) == 1)) else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "questions_n": tot,
            "answered_n": got_ans,
            "unanswered_n": tot - got_ans,
            "quoted_n": got_qt,
            "quoted_bps": qbps,
            "unanswered_ids": sorted(open_q),
            "all_grounded": (got_ans == tot) and (got_qt == tot),
        }

    def fn_check_lec_gloss(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_in, t_in = d["syllabus"], d["transcript"]
        for val in (s_in, t_in):
            if type(val) is not str or len(val) > 2000 or not val.isascii() or "\n" in val or "\r" in val or any(ord(c) < 32 or ord(c) == 127 for c in val):
                return u.inv(tid, "bad_input")
        kterms = [x.strip() for x in s_in.split("|") if x.strip()]
        if not (1 <= len(kterms) <= 20) or len({x.lower() for x in kterms}) != len(kterms):
            return u.inv(tid, "bad_input")
        trows = [x.strip() for x in t_in.strip().split(";") if x.strip()]
        if not (1 <= len(trows) <= 30):
            return u.inv(tid, "bad_input")
        entries = []
        for row in trows:
            if "|" not in row:
                return u.inv(tid, "bad_input")
            t_s, body = row.split("|", 1)
            t_s, body = t_s.strip(), body.strip()
            if ":" not in t_s or not body:
                return u.inv(tid, "bad_input")
            m_s, s_s = t_s.split(":", 1)
            if len(m_s) not in (2, 3) or (len(m_s) == 3 and m_s[0] == "0") or len(s_s) != 2 or not (u.digits(m_s) and u.digits(s_s)):
                return u.inv(tid, "bad_input")
            if int(m_s) > 180 or int(s_s) > 59:
                return u.inv(tid, "bad_input")
            entries.append((t_s, body.lower()))
        out_g = []
        miss_t = []
        for kt in sorted(kterms):
            needle = kt.lower()
            found_ts = None
            for t_s, low_b in entries:
                if needle in low_b:
                    found_ts = t_s
                    break
            if found_ts is None:
                miss_t.append(kt)
            else:
                out_g.append(kt + "@" + found_ts)
        n_syl = len(kterms)
        n_fnd = len(out_g)
        q, rem = divmod(n_fnd * 10000, n_syl)
        cbps = q + (1 if (rem * 2 > n_syl or (rem * 2 == n_syl and (q & 1) == 1)) else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "syllabus_n": n_syl,
            "found_n": n_fnd,
            "missing_terms": miss_t,
            "cov_bps": cbps,
            "glossary": out_g,
            "glossary_ready": len(miss_t) == 0,
        }

    def fn_check_diarize_rep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        r_in, t_in = d["roster"], d["turns"]
        for val in (r_in, t_in):
            if type(val) is not str or len(val) > 2000 or not val.isascii() or "\n" in val or "\r" in val or any(ord(c) < 32 or ord(c) == 127 for c in val):
                return u.inv(tid, "bad_input")
        r_items = [x.strip() for x in r_in.strip().split(";") if x.strip()]
        if not (1 <= len(r_items) <= 15):
            return u.inv(tid, "bad_input")
        rmap = {}
        for ri in r_items:
            if "=" not in ri:
                return u.inv(tid, "bad_input")
            k, v = ri.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in rmap:
                return u.inv(tid, "bad_input")
            rmap[k] = v
        t_items = [x.strip() for x in t_in.strip().split(";") if x.strip()]
        if not (1 <= len(t_items) <= 30):
            return u.inv(tid, "bad_input")
        last_st = -1
        hi_end = -1
        ok_map = 0
        ov_cnt = 0
        unk = set()
        for ti in t_items:
            cols = [c.strip() for c in ti.split("|")]
            if len(cols) != 3 or not cols[0] or not (u.digits(cols[1]) and u.digits(cols[2])) or len(cols[1]) > 6 or len(cols[2]) > 6:
                return u.inv(tid, "bad_input")
            sp, st_s, en_s = cols[0], int(cols[1]), int(cols[2])
            if st_s < last_st or en_s <= st_s or en_s > 86400:
                return u.inv(tid, "bad_input")
            if hi_end != -1 and st_s < hi_end:
                ov_cnt += 1
            last_st = st_s
            if en_s > hi_end:
                hi_end = en_s
            if sp in rmap:
                ok_map += 1
            else:
                unk.add(sp)
        tot = len(t_items)
        unm = tot - ok_map
        q, rem = divmod(ok_map * 10000, tot)
        mbps = q + (1 if (rem * 2 > tot or (rem * 2 == tot and (q & 1) == 1)) else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "turns_n": tot,
            "mapped_n": ok_map,
            "unmapped_n": unm,
            "overlaps_n": ov_cnt,
            "mapped_bps": mbps,
            "unmapped_speakers": sorted(unk),
            "diarization_clean": (unm == 0) and (ov_cnt == 0),
        }

    CHECK_FNS = {
        "onet-3524-prepare-alter-trace-maps-charts": fn_check_trace_map,
        "onet-3526-study-legal-records-establish-boundaries": fn_check_parcel_bnd,
        "ops-omni-interview-qna-pair-map": fn_check_qna_pair,
        "ops-omni-lecture-keyterm-glossary": fn_check_lec_gloss,
        "ops-omni-meeting-diarize-repair": fn_check_diarize_rep,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare colored drawings of landscape and interior designs for presentation to client": "onet-21937-prepare-colored-drawings-landscape-interior",
  "Calculate heat loss and gain of buildings and structures to determine required equipment specifications": "onet-21941-calculate-heat-loss-gain-buildings",
  "Prepare cost estimates, contracts, bidding documents": "onet-21942-prepare-cost-estimates-contracts-bidding",
  "Review rough sketches, drawings, specifications": "onet-21944-review-rough-sketches-drawings-specifications",
  "Review completed construction drawings and cost estimates for accuracy and conformity to standards and regulations": "onet-21948-review-completed-construction-drawings-cost",
  "Examine electronic schematics and supporting documents to develop, compute": "onet-21949-examine-electronic-schematics-supporting-document",
  "Draft detail and assembly drawings of design components, circuitry or printed circuit boards": "onet-21951-draft-detail-assembly-drawings-design",
  "Compare logic element configuration on display screen with engineering schematics and calculate figures": "onet-21963-compare-logic-element-configuration-display",
  "Review blueprints to determine customer requirements and consult with assembler regarding schematics": "onet-21965-review-blueprints-customer-requirements-consult",
  "Write technical reports and draw charts that display statistics and data": "onet-21969-write-technical-reports-draw-charts",
  "Prepare and interpret specifications, calculating weights, volumes, or stress factors": "onet-21972-prepare-interpret-specifications-calculating-weig",
  "Create bills of materials": "onet-24018-create-bills",
  "Compile data required for map preparation": "onet-3517-compile-data-required-map-preparation",
  "Determine map content and layout, as well as production specifications such as scale, size, projection": "onet-3519-map-content-layout-well-production",
  "Prepare and alter trace maps, charts, tables, detailed drawings": "onet-3524-prepare-alter-trace-maps-charts",
  "Study legal records to establish boundaries of local, national, and international properties": "onet-3526-study-legal-records-establish-boundaries",
  "User-research interview ASR transcript to quote-grounded Q&A JSON": "ops-omni-interview-qna-pair-map",
  "Recorded lecture ASR transcript + syllabus terms to timestamped glossary": "ops-omni-lecture-keyterm-glossary",
  "Raw diarized meeting ASR transcript to roster-mapped turn JSON": "ops-omni-meeting-diarize-repair",
  "Soil-test N-P-K lbs/acre target + fertilizer grade to exact bag order": "soil-npk-fertilizer-calc"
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
