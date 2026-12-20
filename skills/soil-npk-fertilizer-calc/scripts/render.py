#!/usr/bin/env python3
"""Deterministic renderer for soil-npk-fertilizer-calc."""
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

    def fn_render_soil_npk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ac = u.int_in(d["acres"], 1, 10000)
        nr = u.int_in(d["n_rate"], 5, 400)
        pr = u.int_in(d["p_rate"], 0, 400)
        kr = u.int_in(d["k_rate"], 0, 400)
        bl = u.int_in(d["bag_lb"], 20, 2000)
        grd = u.str_id(d["npk_grade"], 16)
        if None in (ac, nr, pr, kr, bl) or grd is None:
            return u.inv(tid, "bad_input")
        gparts = [x.strip() for x in grd.split("-")]
        if len(gparts) != 3 or not all(u.digits(x) for x in gparts):
            return u.inv(tid, "bad_input")
        np_, pp_, kp_ = int(gparts[0]), int(gparts[1]), int(gparts[2])
        if not (1 <= np_ <= 82 and 0 <= pp_ <= 60 and 0 <= kp_ <= 62) or (np_ + pp_ + kp_ > 100):
            return u.inv(tid, "bad_input")
        tot_n = ac * nr
        prod_lb = u.div_he(tot_n * 100, np_)
        p_app = u.div_he(prod_lb * pp_, 100)
        k_app = u.div_he(prod_lb * kp_, 100)
        p_def = max(0, ac * pr - p_app)
        k_def = max(0, ac * kr - k_app)
        bags = (prod_lb + bl - 1) // bl
        return {
            "task_id": tid,
            "status": "valid",
            "total_n_lb": tot_n,
            "fert_lb": prod_lb,
            "p2o5_applied_lb": p_app,
            "k2o_applied_lb": k_app,
            "p2o5_deficit_lb": p_def,
            "k2o_deficit_lb": k_def,
            "bags_needed": bags,
            "npk_balanced": p_def == 0 and k_def == 0,
        }

    def fn_render_color_draw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sh = u.int_in(d["sheets"], 1, 500)
        rd = u.int_in(d["colored"], 0, 500)
        pl = u.int_in(d["palette_n"], 1, 64)
        if None in (sh, rd, pl) or rd > sh:
            return u.inv(tid, "bad_input")
        rem = sh - rd
        done_bps = u.div_he(rd * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_sheets": rem,
            "done_bps": done_bps,
            "client_ready": rem == 0 and pl <= 12,
        }

    def fn_render_heat_load(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ar = u.int_in(d["area_sf"], 100, 500000)
        df = u.int_in(d["delta_f"], 5, 120)
        ux = u.int_in(d["u_x1000"], 20, 1200)
        if None in (ar, df, ux):
            return u.inv(tid, "bad_input")
        btuh = u.div_he(ar * df * ux, 1000)
        tons_x10 = u.div_he(btuh * 10, 12000)
        kw_x10 = u.div_he(btuh * 10, 3412)
        return {
            "task_id": tid,
            "status": "valid",
            "load_btuh": btuh,
            "tons_x10": tons_x10,
            "kw_x10": kw_x10,
        }

    def fn_render_bid_est(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mt = u.int_in(d["mat_usd"], 100, 100000000)
        lb = u.int_in(d["lab_usd"], 100, 100000000)
        cb = u.int_in(d["cont_bps"], 0, 3000)
        ob = u.int_in(d["ohp_bps"], 0, 3500)
        if None in (mt, lb, cb, ob):
            return u.inv(tid, "bad_input")
        direct = mt + lb
        cont = u.div_he(direct * cb, 10000)
        ohp = u.div_he((direct + cont) * ob, 10000)
        bid = direct + cont + ohp
        return {
            "task_id": tid,
            "status": "valid",
            "direct_usd": direct,
            "contingency_usd": cont,
            "ohp_usd": ohp,
            "total_bid_usd": bid,
        }

    def fn_render_sketch_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sk = u.int_in(d["sketches"], 1, 5000)
        dm = u.int_in(d["dims_ok"], 0, 5000)
        sp = u.int_in(d["spec_ok"], 0, 5000)
        if None in (sk, dm, sp) or dm > sk or sp > sk:
            return u.inv(tid, "bad_input")
        dim_gaps = sk - dm
        spec_gaps = sk - sp
        pass_bps = u.div_he(min(dm, sp) * 10000, sk)
        return {
            "task_id": tid,
            "status": "valid",
            "dim_gaps": dim_gaps,
            "spec_gaps": spec_gaps,
            "ready_bps": pass_bps,
            "sketch_approved": dim_gaps == 0 and spec_gaps == 0,
        }

    RENDER_FNS = {
        "soil-npk-fertilizer-calc": fn_render_soil_npk,
        "onet-21937-prepare-colored-drawings-landscape-interior": fn_render_color_draw,
        "onet-21941-calculate-heat-loss-gain-buildings": fn_render_heat_load,
        "onet-21942-prepare-cost-estimates-contracts-bidding": fn_render_bid_est,
        "onet-21944-review-rough-sketches-drawings-specifications": fn_render_sketch_rev,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_cd_review(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        es = u.int_in(d["est_usd"], 1000, 500000000)
        cp = u.int_in(d["cap_usd"], 1000, 500000000)
        ce = u.int_in(d["code_errs"], 0, 5000)
        if None in (es, cp, ce):
            return u.inv(tid, "bad_input")
        over_usd = max(0, es - cp)
        ratio_bps = u.div_he(es * 10000, cp)
        permit_ok = over_usd == 0 and ce == 0
        return {
            "task_id": tid,
            "status": "valid",
            "over_cap_usd": over_usd,
            "est_to_cap_bps": ratio_bps,
            "permit_ready": permit_ok,
        }

    def fn_render_elec_schem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        vm = u.int_in(d["v_mv"], 1000, 48000)
        ro = u.int_in(d["r_ohm"], 10, 1000000)
        pm = u.int_in(d["max_mw"], 10, 50000)
        if None in (vm, ro, pm):
            return u.inv(tid, "bad_input")
        i_ua = u.div_he(vm * 1000, ro)
        p_mw = u.div_he(vm * vm, ro * 1000)
        safe = p_mw * 2 <= pm
        return {
            "task_id": tid,
            "status": "valid",
            "current_ua": i_ua,
            "power_mw": p_mw,
            "derated_ok": safe,
        }

    def fn_render_pcb_draft(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pt = u.int_in(d["parts"], 1, 50000)
        pl = u.int_in(d["placed"], 0, 50000)
        dr = u.int_in(d["drc_errs"], 0, 50000)
        if None in (pt, pl, dr) or pl > pt:
            return u.inv(tid, "bad_input")
        unplaced = pt - pl
        place_bps = u.div_he(pl * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "unplaced_parts": unplaced,
            "placed_bps": place_bps,
            "gerber_ready": unplaced == 0 and dr == 0,
        }

    def fn_render_logic_cfg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gt = u.int_in(d["gates"], 1, 500000)
        mt = u.int_in(d["matched"], 0, 500000)
        fm = u.int_in(d["fanout_max"], 1, 64)
        if None in (gt, mt, fm) or mt > gt:
            return u.inv(tid, "bad_input")
        mism = gt - mt
        match_bps = u.div_he(mt * 10000, gt)
        ok_cfg = mism == 0 and fm <= 16
        return {
            "task_id": tid,
            "status": "valid",
            "mismatch_gates": mism,
            "match_bps": match_bps,
            "logic_pass": ok_cfg,
        }

    def fn_render_bp_reqs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rq = u.int_in(d["reqs"], 1, 5000)
        mc = u.int_in(d["met_cnt"], 0, 5000)
        rf = u.int_in(d["rfi_open"], 0, 5000)
        if None in (rq, mc, rf) or mc > rq:
            return u.inv(tid, "bad_input")
        gaps = rq - mc
        met_bps = u.div_he(mc * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "unmet_reqs": gaps,
            "met_bps": met_bps,
            "build_cleared": gaps == 0 and rf == 0,
        }

    RENDER_FNS = {
        "onet-21948-review-completed-construction-drawings-cost": fn_render_cd_review,
        "onet-21949-examine-electronic-schematics-supporting-document": fn_render_elec_schem,
        "onet-21951-draft-detail-assembly-drawings-design": fn_render_pcb_draft,
        "onet-21963-compare-logic-element-configuration-display": fn_render_logic_cfg,
        "onet-21965-review-blueprints-customer-requirements-consult": fn_render_bp_reqs,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_tech_chart(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sn = u.int_in(d["series_n"], 1, 200)
        pe = u.int_in(d["pts_each"], 2, 10000)
        tb = u.int_in(d["tables_n"], 0, 200)
        if None in (sn, pe, tb):
            return u.inv(tid, "bad_input")
        tot_pts = sn * pe
        pages_est = (sn + tb + 1) // 2
        dense = tot_pts > 5000
        return {
            "task_id": tid,
            "status": "valid",
            "total_points": tot_pts,
            "est_pages": pages_est,
            "high_density": dense,
        }

    def fn_render_stress_spec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lk = u.int_in(d["load_kn"], 1, 1000000)
        am = u.int_in(d["area_mm2"], 1, 1000000)
        ym = u.int_in(d["yield_mpa"], 50, 2000)
        if None in (lk, am, ym):
            return u.inv(tid, "bad_input")
        stress_mpa = u.div_he(lk * 1000, am)
        sf_x100 = u.div_he(ym * 100, stress_mpa) if stress_mpa > 0 else 99999
        return {
            "task_id": tid,
            "status": "valid",
            "stress_mpa": stress_mpa,
            "safety_x100": sf_x100,
            "factor_ok": sf_x100 >= 150,
        }

    def fn_render_bom_create(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        aq = u.int_in(d["assy_qty"], 1, 50000)
        uc = u.int_in(d["unit_c"], 1, 10000000)
        sb = u.int_in(d["scrap_bps"], 0, 2500)
        if None in (aq, uc, sb):
            return u.inv(tid, "bad_input")
        gross_qty = u.div_he(aq * (10000 + sb), 10000)
        bom_c = gross_qty * uc
        scrap_qty = gross_qty - aq
        return {
            "task_id": tid,
            "status": "valid",
            "gross_qty": gross_qty,
            "scrap_qty": scrap_qty,
            "bom_cents": bom_c,
        }

    def fn_render_map_compile(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ly = u.int_in(d["layers"], 1, 500)
        gr = u.int_in(d["georef_ok"], 0, 500)
        at = u.int_in(d["attr_ok"], 0, 500)
        if None in (ly, gr, at) or gr > ly or at > ly:
            return u.inv(tid, "bad_input")
        miss_geo = ly - gr
        miss_atr = ly - at
        ready_bps = u.div_he(min(gr, at) * 10000, ly)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_georef": miss_geo,
            "missing_attr": miss_atr,
            "ready_bps": ready_bps,
            "map_ready": miss_geo == 0 and miss_atr == 0,
        }

    def fn_render_map_scale(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gm = u.int_in(d["ground_m"], 10, 10000000)
        sd = u.int_in(d["scale_den"], 100, 1000000)
        sm = u.int_in(d["sheet_mm"], 100, 2000)
        if None in (gm, sd, sm):
            return u.inv(tid, "bad_input")
        map_mm = u.div_he(gm * 1000, sd)
        fits = map_mm <= sm
        margin_mm = sm - map_mm
        return {
            "task_id": tid,
            "status": "valid",
            "map_span_mm": map_mm,
            "margin_mm": margin_mm,
            "fits_sheet": fits,
        }

    RENDER_FNS = {
        "onet-21969-write-technical-reports-draw-charts": fn_render_tech_chart,
        "onet-21972-prepare-interpret-specifications-calculating-weig": fn_render_stress_spec,
        "onet-24018-create-bills": fn_render_bom_create,
        "onet-3517-compile-data-required-map-preparation": fn_render_map_compile,
        "onet-3519-map-content-layout-well-production": fn_render_map_scale,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_trace_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ct = u.int_in(d["contours"], 1, 100000)
        tr = u.int_in(d["traced"], 0, 100000)
        ed = u.int_in(d["edits"], 0, 100000)
        if None in (ct, tr, ed) or tr > ct:
            return u.inv(tid, "bad_input")
        left = ct - tr
        prog_bps = u.div_he(tr * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "untraced": left,
            "progress_bps": prog_bps,
            "trace_complete": left == 0,
            "edit_count": ed,
        }

    def fn_render_parcel_bnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dm = u.int_in(d["deed_m2"], 10, 100000000)
        sm = u.int_in(d["survey_m2"], 10, 100000000)
        tb = u.int_in(d["tol_bps"], 10, 500)
        if None in (dm, sm, tb):
            return u.inv(tid, "bad_input")
        diff_m2 = sm - dm
        abs_bps = u.div_he(abs(diff_m2) * 10000, dm)
        within = abs_bps <= tb
        return {
            "task_id": tid,
            "status": "valid",
            "area_diff_m2": diff_m2,
            "drift_bps": abs_bps,
            "boundary_ok": within,
        }

    def fn_render_qna_pair(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["transcript"]
        if type(raw) is not str or len(raw) > 2000 or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        seen = set()
        ans_n = 0
        qt_n = 0
        unans_ids = []
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 4:
                return u.inv(tid, "bad_input")
            qid, ask_s, ans_s, quote = ps
            if not qid or qid in seen or not u.digits(ask_s) or len(ask_s) > 6 or not quote:
                return u.inv(tid, "bad_input")
            ask_v = int(ask_s)
            if ask_v > 86400:
                return u.inv(tid, "bad_input")
            seen.add(qid)
            if ans_s == "-":
                if quote != "-":
                    return u.inv(tid, "bad_input")
                unans_ids.append(qid)
            else:
                if not u.digits(ans_s) or len(ans_s) > 6:
                    return u.inv(tid, "bad_input")
                ans_v = int(ans_s)
                if ans_v < ask_v or ans_v > 86400:
                    return u.inv(tid, "bad_input")
                ans_n += 1
                if quote != "-":
                    qt_n += 1
        qs = len(rows)
        unans_ids.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "questions_n": qs,
            "answered_n": ans_n,
            "unanswered_n": qs - ans_n,
            "quoted_n": qt_n,
            "quoted_bps": u.div_he(qt_n * 10000, qs),
            "unanswered_ids": unans_ids,
            "all_grounded": ans_n == qs and qt_n == qs,
        }

    def fn_render_lec_gloss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        syl_raw, tr_raw = d["syllabus"], d["transcript"]
        for s in (syl_raw, tr_raw):
            if type(s) is not str or len(s) > 2000 or not s.isascii() or "\n" in s or "\r" in s or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
        terms = [x.strip() for x in syl_raw.split("|") if x.strip()]
        if not (1 <= len(terms) <= 20) or len(set(t.lower() for t in terms)) != len(terms):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in tr_raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        parsed_rows = []
        for r in rows:
            if "|" not in r:
                return u.inv(tid, "bad_input")
            ts, txt = r.split("|", 1)
            ts, txt = ts.strip(), txt.strip()
            if ":" not in ts or not txt:
                return u.inv(tid, "bad_input")
            mm_s, ss_s = ts.split(":", 1)
            if len(mm_s) not in (2, 3) or (len(mm_s) == 3 and mm_s[0] == "0") or len(ss_s) != 2 or not (u.digits(mm_s) and u.digits(ss_s)):
                return u.inv(tid, "bad_input")
            mm, ss = int(mm_s), int(ss_s)
            if mm > 180 or ss > 59:
                return u.inv(tid, "bad_input")
            parsed_rows.append((ts, txt.lower()))
        glossary = []
        missing = []
        for term in sorted(terms):
            tl = term.lower()
            hit_ts = None
            for ts, low_txt in parsed_rows:
                if tl in low_txt:
                    hit_ts = ts
                    break
            if hit_ts is not None:
                glossary.append(f"{term}@{hit_ts}")
            else:
                missing.append(term)
        sy = len(terms)
        fn = len(glossary)
        return {
            "task_id": tid,
            "status": "valid",
            "syllabus_n": sy,
            "found_n": fn,
            "missing_terms": missing,
            "cov_bps": u.div_he(fn * 10000, sy),
            "glossary": glossary,
            "glossary_ready": len(missing) == 0,
        }

    def fn_render_diarize_rep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ros_raw, trn_raw = d["roster"], d["turns"]
        for s in (ros_raw, trn_raw):
            if type(s) is not str or len(s) > 2000 or not s.isascii() or "\n" in s or "\r" in s or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
        ros_rows = [x.strip() for x in ros_raw.strip().split(";") if x.strip()]
        if not (1 <= len(ros_rows) <= 15):
            return u.inv(tid, "bad_input")
        roster = {}
        for r in ros_rows:
            if "=" not in r:
                return u.inv(tid, "bad_input")
            sid_k, name = r.split("=", 1)
            sid_k, name = sid_k.strip(), name.strip()
            if not sid_k or not name or sid_k in roster:
                return u.inv(tid, "bad_input")
            roster[sid_k] = name
        trn_rows = [x.strip() for x in trn_raw.strip().split(";") if x.strip()]
        if not (1 <= len(trn_rows) <= 30):
            return u.inv(tid, "bad_input")
        prev_st = -1
        max_end = -1
        mapped_n = 0
        ovl_n = 0
        unmapped_spks = set()
        for r in trn_rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 3 or not ps[0] or not (u.digits(ps[1]) and u.digits(ps[2])) or len(ps[1]) > 6 or len(ps[2]) > 6:
                return u.inv(tid, "bad_input")
            spk, st, en = ps[0], int(ps[1]), int(ps[2])
            if st < prev_st or en <= st or en > 86400:
                return u.inv(tid, "bad_input")
            if max_end != -1 and st < max_end:
                ovl_n += 1
            prev_st = st
            if en > max_end:
                max_end = en
            if spk in roster:
                mapped_n += 1
            else:
                unmapped_spks.add(spk)
        tn = len(trn_rows)
        unm = tn - mapped_n
        return {
            "task_id": tid,
            "status": "valid",
            "turns_n": tn,
            "mapped_n": mapped_n,
            "unmapped_n": unm,
            "overlaps_n": ovl_n,
            "mapped_bps": u.div_he(mapped_n * 10000, tn),
            "unmapped_speakers": sorted(unmapped_spks),
            "diarization_clean": unm == 0 and ovl_n == 0,
        }

    RENDER_FNS = {
        "onet-3524-prepare-alter-trace-maps-charts": fn_render_trace_map,
        "onet-3526-study-legal-records-establish-boundaries": fn_render_parcel_bnd,
        "ops-omni-interview-qna-pair-map": fn_render_qna_pair,
        "ops-omni-lecture-keyterm-glossary": fn_render_lec_gloss,
        "ops-omni-meeting-diarize-repair": fn_render_diarize_rep,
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
