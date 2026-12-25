#!/usr/bin/env python3
"""Deterministic renderer for mfg-cmu-masonry-mortar-grout-qty."""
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
  "mfg-cmu-masonry-mortar-grout-qty": "mfg-cmu-masonry-mortar-grout-qty",
  "mfg-commercial-irrigation-takeoff": "mfg-commercial-irrigation-takeoff",
  "mfg-concrete-formwork-tie-press": "mfg-concrete-formwork-tie-press",
  "mfg-mwbc-neutral-handle-tie-qa": "mfg-mwbc-neutral-handle-tie-qa",
  "mfg-nec-ch9-conduit-fill-size": "mfg-nec-ch9-conduit-fill-size",
  "mfg-nec220-kitchen-welder-demand": "mfg-nec220-kitchen-welder-demand",
  "mfg-nec250-gec-egc-ground-size": "mfg-nec250-gec-egc-ground-size",
  "mfg-retaining-wall-geogrid-qty": "mfg-retaining-wall-geogrid-qty",
  "mfg-roof-drain-scupper-ipc-calc": "mfg-roof-drain-scupper-ipc-calc",
  "mfg-roof-uplift-zone-nail-calc": "mfg-roof-uplift-zone-nail-calc",
  "onet-11628-test-new-they-working-order": "onet-11628-test-new-they-working-order",
  "onet-11631-maintain-records-equipment-maintenance-repairs": "onet-11631-maintain-records-equipment-maintenance-repairs",
  "onet-11633-maintain-parts-inventories-order-any": "onet-11633-maintain-parts-inventories-order-any",
  "onet-11638-complete-repair-bills-shop-records": "onet-11638-complete-repair-bills-shop-records",
  "onet-11641-enter-computers-copy-programs-one": "onet-11641-enter-computers-copy-programs-one",
  "onet-11642-read-specifications-blueprints-charts-schematics": "onet-11642-read-specifications-blueprints-charts-schematics",
  "onet-11644-analyze-equipment-performance-records-assess": "onet-11644-analyze-equipment-performance-records-assess",
  "onet-13837-collect-coins-bills-machines-prepare": "onet-13837-collect-coins-bills-machines-prepare",
  "onet-13843-record-transaction-forms-logs-notify": "onet-13843-record-transaction-forms-logs-notify",
  "onet-13845-maintain-records-machine-maintenance-repair": "onet-13845-maintain-records-machine-maintenance-repair"
}
REQ_FIELDS = {
  "mfg-cmu-masonry-mortar-grout-qty": [
    "wall_sf",
    "rebar_oc",
    "waste_pct"
  ],
  "mfg-commercial-irrigation-takeoff": [
    "zones",
    "pipe_lf",
    "heads_n"
  ],
  "mfg-concrete-formwork-tie-press": [
    "pour_fph",
    "temp_f",
    "tie_cap_lb"
  ],
  "mfg-mwbc-neutral-handle-tie-qa": [
    "circuits",
    "tied_ok",
    "neut_amps"
  ],
  "mfg-nec-ch9-conduit-fill-size": [
    "wire_area",
    "cond_area",
    "wires_n"
  ],
  "mfg-nec220-kitchen-welder-demand": [
    "units",
    "conn_kva",
    "demand_pct"
  ],
  "mfg-nec250-gec-egc-ground-size": [
    "ocpd_amps",
    "egc_awg",
    "gec_awg"
  ],
  "mfg-retaining-wall-geogrid-qty": [
    "len_ft",
    "hgt_ft",
    "grid_step"
  ],
  "mfg-roof-drain-scupper-ipc-calc": [
    "area_sf",
    "rain_in10",
    "drain_gpm"
  ],
  "mfg-roof-uplift-zone-nail-calc": [
    "roof_l",
    "roof_w",
    "edge_ft"
  ],
  "onet-11628-test-new-they-working-order": [
    "checks",
    "passed",
    "crit_fail"
  ],
  "onet-11631-maintain-records-equipment-maintenance-repairs": [
    "work_ord",
    "closed_wo",
    "overdue_wo"
  ],
  "onet-11633-maintain-parts-inventories-order-any": [
    "on_hand",
    "min_par",
    "unit_cost"
  ],
  "onet-11638-complete-repair-bills-shop-records": [
    "labor_min",
    "rate_hr",
    "parts_cts"
  ],
  "onet-11641-enter-computers-copy-programs-one": [
    "blocks_n",
    "verified",
    "crc_err"
  ],
  "onet-11642-read-specifications-blueprints-charts-schematics": [
    "nom_um",
    "meas_um",
    "tol_um"
  ],
  "onet-11644-analyze-equipment-performance-records-assess": [
    "run_min",
    "down_min",
    "faults"
  ],
  "onet-13837-collect-coins-bills-machines-prepare": [
    "coins_cts",
    "bills_cts",
    "comm_bps"
  ],
  "onet-13843-record-transaction-forms-logs-notify": [
    "tx_count",
    "matched",
    "notified"
  ],
  "onet-13845-maintain-records-machine-maintenance-repair": [
    "machines",
    "serviced",
    "repairs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-cmu-masonry-mortar-grout-qty": [
    "rebar_oc",
    "wall_sf",
    "waste_pct"
  ],
  "mfg-commercial-irrigation-takeoff": [
    "heads_n",
    "pipe_lf",
    "zones"
  ],
  "mfg-concrete-formwork-tie-press": [
    "pour_fph",
    "temp_f",
    "tie_cap_lb"
  ],
  "mfg-mwbc-neutral-handle-tie-qa": [
    "circuits",
    "neut_amps",
    "tied_ok"
  ],
  "mfg-nec-ch9-conduit-fill-size": [
    "cond_area",
    "wire_area",
    "wires_n"
  ],
  "mfg-nec220-kitchen-welder-demand": [
    "conn_kva",
    "demand_pct",
    "units"
  ],
  "mfg-nec250-gec-egc-ground-size": [
    "egc_awg",
    "gec_awg",
    "ocpd_amps"
  ],
  "mfg-retaining-wall-geogrid-qty": [
    "grid_step",
    "hgt_ft",
    "len_ft"
  ],
  "mfg-roof-drain-scupper-ipc-calc": [
    "area_sf",
    "drain_gpm",
    "rain_in10"
  ],
  "mfg-roof-uplift-zone-nail-calc": [
    "edge_ft",
    "roof_l",
    "roof_w"
  ],
  "onet-11628-test-new-they-working-order": [
    "checks",
    "crit_fail",
    "passed"
  ],
  "onet-11631-maintain-records-equipment-maintenance-repairs": [
    "closed_wo",
    "overdue_wo",
    "work_ord"
  ],
  "onet-11633-maintain-parts-inventories-order-any": [
    "min_par",
    "on_hand",
    "unit_cost"
  ],
  "onet-11638-complete-repair-bills-shop-records": [
    "labor_min",
    "parts_cts",
    "rate_hr"
  ],
  "onet-11641-enter-computers-copy-programs-one": [
    "blocks_n",
    "crc_err",
    "verified"
  ],
  "onet-11642-read-specifications-blueprints-charts-schematics": [
    "meas_um",
    "nom_um",
    "tol_um"
  ],
  "onet-11644-analyze-equipment-performance-records-assess": [
    "down_min",
    "faults",
    "run_min"
  ],
  "onet-13837-collect-coins-bills-machines-prepare": [
    "bills_cts",
    "coins_cts",
    "comm_bps"
  ],
  "onet-13843-record-transaction-forms-logs-notify": [
    "matched",
    "notified",
    "tx_count"
  ],
  "onet-13845-maintain-records-machine-maintenance-repair": [
    "machines",
    "repairs",
    "serviced"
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

    def fn_render_cmu_qty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ws = u.int_in(d["wall_sf"], 10, 100000)
        ro = u.int_in(d["rebar_oc"], 8, 48)
        wp = u.int_in(d["waste_pct"], 0, 25)
        if None in (ws, ro, wp):
            return u.inv(tid, "bad_input")
        raw_blk = u.div_he(ws * 1125, 1000)
        tot_blk = u.div_he(raw_blk * (100 + wp), 100)
        mortar_bags = (tot_blk + 11) // 12
        grout_cf = u.div_he(ws * 12, ro)
        return {
            "task_id": tid,
            "status": "valid",
            "cmu_blocks": tot_blk,
            "mortar_bags": mortar_bags,
            "grout_cf": grout_cf,
        }

    def fn_render_irrig_tk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        zn = u.int_in(d["zones"], 1, 200)
        pl = u.int_in(d["pipe_lf"], 20, 100000)
        hd = u.int_in(d["heads_n"], 1, 5000)
        if None in (zn, pl, hd):
            return u.inv(tid, "bad_input")
        sticks_20 = (pl + 19) // 20
        wire_lf = pl + zn * 10
        heads_per_z = u.div_he(hd, zn)
        return {
            "task_id": tid,
            "status": "valid",
            "pvc_sticks_20ft": sticks_20,
            "wire_14awg_lf": wire_lf,
            "heads_per_zone": heads_per_z,
        }

    def fn_render_form_tie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pr = u.int_in(d["pour_fph"], 1, 20)
        tf = u.int_in(d["temp_f"], 35, 110)
        tc = u.int_in(d["tie_cap_lb"], 1000, 20000)
        if None in (pr, tf, tc):
            return u.inv(tid, "bad_input")
        press_psf = min(2000, 150 + u.div_he(9000 * pr, tf))
        trib_sf_x10 = u.div_he(tc * 10, press_psf)
        return {
            "task_id": tid,
            "status": "valid",
            "design_psf": press_psf,
            "max_trib_sf10": trib_sf_x10,
            "tie_ok_4sf": trib_sf_x10 >= 40,
        }

    def fn_render_mwbc_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cr = u.int_in(d["circuits"], 1, 200)
        tk = u.int_in(d["tied_ok"], 0, 200)
        na = u.int_in(d["neut_amps"], 0, 200)
        if None in (cr, tk, na) or tk > cr:
            return u.inv(tid, "bad_input")
        untied = cr - tk
        tied_bps = u.div_he(tk * 10000, cr)
        return {
            "task_id": tid,
            "status": "valid",
            "untied_mwbcs": untied,
            "tied_bps": tied_bps,
            "nec_210_4_pass": untied == 0 and na <= 20,
        }

    def fn_render_cond_fill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        wa = u.int_in(d["wire_area"], 1, 50000)
        ca = u.int_in(d["cond_area"], 10, 500000)
        wn = u.int_in(d["wires_n"], 1, 100)
        if None in (wa, ca, wn):
            return u.inv(tid, "bad_input")
        tot_w = wa * wn
        fill_bps = u.div_he(tot_w * 10000, ca)
        cap_bps = 5300 if wn == 1 else (3100 if wn == 2 else 4000)
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": fill_bps,
            "limit_bps": cap_bps,
            "nec_ch9_pass": fill_bps <= cap_bps,
        }

    RENDER_FNS = {
        "mfg-cmu-masonry-mortar-grout-qty": fn_render_cmu_qty,
        "mfg-commercial-irrigation-takeoff": fn_render_irrig_tk,
        "mfg-concrete-formwork-tie-press": fn_render_form_tie,
        "mfg-mwbc-neutral-handle-tie-qa": fn_render_mwbc_qa,
        "mfg-nec-ch9-conduit-fill-size": fn_render_cond_fill,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_nec_dem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        un = u.int_in(d["units"], 1, 50)
        ck = u.int_in(d["conn_kva"], 1, 5000)
        dp = u.int_in(d["demand_pct"], 50, 100)
        if None in (un, ck, dp):
            return u.inv(tid, "bad_input")
        dem_kva = u.div_he(ck * dp, 100)
        saved_kva = ck - dem_kva
        return {
            "task_id": tid,
            "status": "valid",
            "demand_kva": dem_kva,
            "diversity_saved_kva": saved_kva,
        }

    def fn_render_nec_gnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        oa = u.int_in(d["ocpd_amps"], 15, 1200)
        ea = u.int_in(d["egc_awg"], 1, 14)
        ga = u.int_in(d["gec_awg"], 1, 10)
        if None in (oa, ea, ga):
            return u.inv(tid, "bad_input")
        req_egc = 12 if oa <= 20 else (10 if oa <= 60 else (8 if oa <= 100 else 6))
        egc_ok = ea <= req_egc
        gec_ok = ga <= 6
        return {
            "task_id": tid,
            "status": "valid",
            "req_egc_awg": req_egc,
            "egc_compliant": egc_ok,
            "nec_250_pass": egc_ok and gec_ok,
        }

    def fn_render_ret_wall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lf = u.int_in(d["len_ft"], 5, 2000)
        hf = u.int_in(d["hgt_ft"], 2, 20)
        gs = u.int_in(d["grid_step"], 1, 4)
        if None in (lf, hf, gs):
            return u.inv(tid, "bad_input")
        face_sf = lf * hf
        layers = (hf - 1) // gs
        gravel_cy = (face_sf + 26) // 27
        return {
            "task_id": tid,
            "status": "valid",
            "face_sf": face_sf,
            "geogrid_layers": layers,
            "gravel_cy": gravel_cy,
        }

    def fn_render_roof_drn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ar = u.int_in(d["area_sf"], 100, 500000)
        rn = u.int_in(d["rain_in10"], 10, 120)
        dg = u.int_in(d["drain_gpm"], 20, 2000)
        if None in (ar, rn, dg):
            return u.inv(tid, "bad_input")
        req_gpm = u.div_he(ar * rn, 962)
        drains = (req_gpm + dg - 1) // dg
        return {
            "task_id": tid,
            "status": "valid",
            "design_gpm": req_gpm,
            "min_drains": max(2, drains),
        }

    def fn_render_roof_upl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rl = u.int_in(d["roof_l"], 20, 1000)
        rw = u.int_in(d["roof_w"], 20, 1000)
        ef = u.int_in(d["edge_ft"], 3, 40)
        if None in (rl, rw, ef) or ef * 2 >= min(rl, rw):
            return u.inv(tid, "bad_input")
        z3 = 4 * ef * ef
        z2 = 2 * ef * (rl - 2 * ef) + 2 * ef * (rw - 2 * ef)
        z1 = rl * rw - z2 - z3
        return {
            "task_id": tid,
            "status": "valid",
            "zone1_sf": z1,
            "zone2_sf": z2,
            "zone3_sf": z3,
        }

    RENDER_FNS = {
        "mfg-nec220-kitchen-welder-demand": fn_render_nec_dem,
        "mfg-nec250-gec-egc-ground-size": fn_render_nec_gnd,
        "mfg-retaining-wall-geogrid-qty": fn_render_ret_wall,
        "mfg-roof-drain-scupper-ipc-calc": fn_render_roof_drn,
        "mfg-roof-uplift-zone-nail-calc": fn_render_roof_upl,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_sys_test(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ck = u.int_in(d["checks"], 1, 10000)
        ps = u.int_in(d["passed"], 0, 10000)
        cf = u.int_in(d["crit_fail"], 0, 10000)
        if None in (ck, ps, cf) or ps + cf > ck:
            return u.inv(tid, "bad_input")
        failed = ck - ps
        pass_bps = u.div_he(ps * 10000, ck)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_checks": failed,
            "pass_bps": pass_bps,
            "system_ready": failed == 0 and cf == 0,
        }

    def fn_render_maint_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        wo = u.int_in(d["work_ord"], 1, 50000)
        cl = u.int_in(d["closed_wo"], 0, 50000)
        ov = u.int_in(d["overdue_wo"], 0, 50000)
        if None in (wo, cl, ov) or cl + ov > wo:
            return u.inv(tid, "bad_input")
        open_wo = wo - cl
        close_bps = u.div_he(cl * 10000, wo)
        return {
            "task_id": tid,
            "status": "valid",
            "open_work_orders": open_wo,
            "closed_bps": close_bps,
            "backlog_clean": ov == 0,
        }

    def fn_render_parts_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        oh = u.int_in(d["on_hand"], 0, 100000)
        mp = u.int_in(d["min_par"], 1, 100000)
        uc = u.int_in(d["unit_cost"], 1, 1000000)
        if None in (oh, mp, uc):
            return u.inv(tid, "bad_input")
        order_qty = max(0, mp - oh)
        order_cost = order_qty * uc
        return {
            "task_id": tid,
            "status": "valid",
            "reorder_qty": order_qty,
            "reorder_cost": order_cost,
            "needs_order": order_qty > 0,
        }

    def fn_render_rep_bills(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lm = u.int_in(d["labor_min"], 1, 10000)
        rh = u.int_in(d["rate_hr"], 1000, 50000)
        pc = u.int_in(d["parts_cts"], 0, 10000000)
        if None in (lm, rh, pc):
            return u.inv(tid, "bad_input")
        labor_cts = u.div_he(lm * rh, 60)
        tot_cts = labor_cts + pc
        return {
            "task_id": tid,
            "status": "valid",
            "labor_cents": labor_cts,
            "total_bill_cents": tot_cts,
        }

    def fn_render_prog_copy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bn = u.int_in(d["blocks_n"], 1, 100000)
        vr = u.int_in(d["verified"], 0, 100000)
        ce = u.int_in(d["crc_err"], 0, 100000)
        if None in (bn, vr, ce) or vr + ce > bn:
            return u.inv(tid, "bad_input")
        pending = bn - vr - ce
        ver_bps = u.div_he(vr * 10000, bn)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_blocks": pending,
            "verified_bps": ver_bps,
            "flash_verified": pending == 0 and ce == 0,
        }

    RENDER_FNS = {
        "onet-11628-test-new-they-working-order": fn_render_sys_test,
        "onet-11631-maintain-records-equipment-maintenance-repairs": fn_render_maint_rec,
        "onet-11633-maintain-parts-inventories-order-any": fn_render_parts_inv,
        "onet-11638-complete-repair-bills-shop-records": fn_render_rep_bills,
        "onet-11641-enter-computers-copy-programs-one": fn_render_prog_copy,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_spec_adj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        nm = u.int_in(d["nom_um"], 100, 1000000)
        ms = u.int_in(d["meas_um"], 100, 1000000)
        tl = u.int_in(d["tol_um"], 1, 50000)
        if None in (nm, ms, tl):
            return u.inv(tid, "bad_input")
        err_um = ms - nm
        in_tol = abs(err_um) <= tl
        return {
            "task_id": tid,
            "status": "valid",
            "offset_um": err_um,
            "in_tolerance": in_tol,
            "needs_adjust": not in_tol,
        }

    def fn_render_eq_perf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rm = u.int_in(d["run_min"], 1, 500000)
        dm = u.int_in(d["down_min"], 0, 500000)
        fl = u.int_in(d["faults"], 0, 10000)
        if None in (rm, dm, fl):
            return u.inv(tid, "bad_input")
        tot = rm + dm
        avail_bps = u.div_he(rm * 10000, tot)
        mtbf_min = rm if fl == 0 else u.div_he(rm, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "availability_bps": avail_bps,
            "mtbf_min": mtbf_min,
            "meets_sla": avail_bps >= 9500,
        }

    def fn_render_vend_set(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cc = u.int_in(d["coins_cts"], 0, 10000000)
        bc = u.int_in(d["bills_cts"], 0, 10000000)
        cm = u.int_in(d["comm_bps"], 0, 5000)
        if None in (cc, bc, cm) or (cc + bc) == 0:
            return u.inv(tid, "bad_input")
        gross = cc + bc
        comm = u.div_he(gross * cm, 10000)
        net = gross - comm
        return {
            "task_id": tid,
            "status": "valid",
            "gross_cents": gross,
            "commission_cents": comm,
            "net_settle_cents": net,
        }

    def fn_render_tx_logs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tx = u.int_in(d["tx_count"], 1, 100000)
        mt = u.int_in(d["matched"], 0, 100000)
        nt = u.int_in(d["notified"], 0, 100000)
        if None in (tx, mt, nt) or mt > tx or nt > (tx - mt):
            return u.inv(tid, "bad_input")
        disc = tx - mt
        unnot = disc - nt
        return {
            "task_id": tid,
            "status": "valid",
            "discrepancies": disc,
            "unnotified_disc": unnot,
            "logs_reconciled": unnot == 0,
        }

    def fn_render_mach_mnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mc = u.int_in(d["machines"], 1, 10000)
        sv = u.int_in(d["serviced"], 0, 10000)
        rp = u.int_in(d["repairs"], 0, 50000)
        if None in (mc, sv, rp) or sv > mc:
            return u.inv(tid, "bad_input")
        unserv = mc - sv
        cov_bps = u.div_he(sv * 10000, mc)
        return {
            "task_id": tid,
            "status": "valid",
            "unserviced_machines": unserv,
            "serviced_bps": cov_bps,
            "pm_complete": unserv == 0,
        }

    RENDER_FNS = {
        "onet-11642-read-specifications-blueprints-charts-schematics": fn_render_spec_adj,
        "onet-11644-analyze-equipment-performance-records-assess": fn_render_eq_perf,
        "onet-13837-collect-coins-bills-machines-prepare": fn_render_vend_set,
        "onet-13843-record-transaction-forms-logs-notify": fn_render_tx_logs,
        "onet-13845-maintain-records-machine-maintenance-repair": fn_render_mach_mnt,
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
