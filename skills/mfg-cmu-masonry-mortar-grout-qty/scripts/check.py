#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-cmu-masonry-mortar-grout-qty."""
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

    def fn_check_cmu_qty(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sf = u.int_in(d["wall_sf"], 10, 100000)
        oc = u.int_in(d["rebar_oc"], 8, 48)
        wt = u.int_in(d["waste_pct"], 0, 25)
        if any(v is None for v in (sf, oc, wt)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        base = rhe(sf * 1125, 1000)
        blks = rhe(base * (100 + wt), 100)
        q, r = divmod(blks, 12)
        bags = q + (1 if r > 0 else 0)
        grt = rhe(sf * 12, oc)
        return {
            "task_id": tid,
            "status": "valid",
            "cmu_blocks": blks,
            "mortar_bags": bags,
            "grout_cf": grt,
        }

    def fn_check_irrig_tk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        z_n = u.int_in(d["zones"], 1, 200)
        p_l = u.int_in(d["pipe_lf"], 20, 100000)
        h_n = u.int_in(d["heads_n"], 1, 5000)
        if any(v is None for v in (z_n, p_l, h_n)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        q, r = divmod(p_l, 20)
        stk = q + (1 if r > 0 else 0)
        wir = p_l + (z_n * 10)
        hpz = rhe(h_n, z_n)
        return {
            "task_id": tid,
            "status": "valid",
            "pvc_sticks_20ft": stk,
            "wire_14awg_lf": wir,
            "heads_per_zone": hpz,
        }

    def fn_check_form_tie(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rt = u.int_in(d["pour_fph"], 1, 20)
        tp = u.int_in(d["temp_f"], 35, 110)
        cp = u.int_in(d["tie_cap_lb"], 1000, 20000)
        if any(v is None for v in (rt, tp, cp)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        raw_p = 150 + rhe(9000 * rt, tp)
        psf = 2000 if raw_p > 2000 else raw_p
        trb = rhe(cp * 10, psf)
        return {
            "task_id": tid,
            "status": "valid",
            "design_psf": psf,
            "max_trib_sf10": trb,
            "tie_ok_4sf": trb >= 40,
        }

    def fn_check_mwbc_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["circuits"], 1, 200)
        ok_t = u.int_in(d["tied_ok"], 0, 200)
        amp = u.int_in(d["neut_amps"], 0, 200)
        if any(v is None for v in (tot, ok_t, amp)) or ok_t > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - ok_t
        bps = rhe(ok_t * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "untied_mwbcs": gap,
            "tied_bps": bps,
            "nec_210_4_pass": (gap == 0) and (amp <= 20),
        }

    def fn_check_cond_fill(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        w_a = u.int_in(d["wire_area"], 1, 50000)
        c_a = u.int_in(d["cond_area"], 10, 500000)
        cnt = u.int_in(d["wires_n"], 1, 100)
        if any(v is None for v in (w_a, c_a, cnt)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        bps = rhe(w_a * cnt * 10000, c_a)
        if cnt == 1:
            lim = 5300
        elif cnt == 2:
            lim = 3100
        else:
            lim = 4000
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": bps,
            "limit_bps": lim,
            "nec_ch9_pass": bps <= lim,
        }

    CHECK_FNS = {
        "mfg-cmu-masonry-mortar-grout-qty": fn_check_cmu_qty,
        "mfg-commercial-irrigation-takeoff": fn_check_irrig_tk,
        "mfg-concrete-formwork-tie-press": fn_check_form_tie,
        "mfg-mwbc-neutral-handle-tie-qa": fn_check_mwbc_qa,
        "mfg-nec-ch9-conduit-fill-size": fn_check_cond_fill,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_nec_dem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["units"], 1, 50)
        kva = u.int_in(d["conn_kva"], 1, 5000)
        pct = u.int_in(d["demand_pct"], 50, 100)
        if any(v is None for v in (cnt, kva, pct)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        dem = rhe(kva * pct, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "demand_kva": dem,
            "diversity_saved_kva": kva - dem,
        }

    def fn_check_nec_gnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        amp = u.int_in(d["ocpd_amps"], 15, 1200)
        egc = u.int_in(d["egc_awg"], 1, 14)
        gec = u.int_in(d["gec_awg"], 1, 10)
        if any(v is None for v in (amp, egc, gec)):
            return u.inv(tid, "bad_input")
        if amp <= 20:
            need = 12
        elif amp <= 60:
            need = 10
        elif amp <= 100:
            need = 8
        else:
            need = 6
        e_ok = egc <= need
        g_ok = gec <= 6
        return {
            "task_id": tid,
            "status": "valid",
            "req_egc_awg": need,
            "egc_compliant": e_ok,
            "nec_250_pass": e_ok and g_ok,
        }

    def fn_check_ret_wall(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ln = u.int_in(d["len_ft"], 5, 2000)
        ht = u.int_in(d["hgt_ft"], 2, 20)
        st = u.int_in(d["grid_step"], 1, 4)
        if any(v is None for v in (ln, ht, st)):
            return u.inv(tid, "bad_input")
        area = ln * ht
        lyrs = (ht - 1) // st
        q, r = divmod(area, 27)
        cy = q + (1 if r > 0 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "face_sf": area,
            "geogrid_layers": lyrs,
            "gravel_cy": cy,
        }

    def fn_check_roof_drn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sf = u.int_in(d["area_sf"], 100, 500000)
        r10 = u.int_in(d["rain_in10"], 10, 120)
        cap = u.int_in(d["drain_gpm"], 20, 2000)
        if any(v is None for v in (sf, r10, cap)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gpm = rhe(sf * r10, 962)
        q, r = divmod(gpm, cap)
        cnt = q + (1 if r > 0 else 0)
        if cnt < 2:
            cnt = 2
        return {
            "task_id": tid,
            "status": "valid",
            "design_gpm": gpm,
            "min_drains": cnt,
        }

    def fn_check_roof_upl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        l_v = u.int_in(d["roof_l"], 20, 1000)
        w_v = u.int_in(d["roof_w"], 20, 1000)
        e_v = u.int_in(d["edge_ft"], 3, 40)
        if any(v is None for v in (l_v, w_v, e_v)) or (e_v * 2 >= l_v or e_v * 2 >= w_v):
            return u.inv(tid, "bad_input")
        in_l = l_v - 2 * e_v
        in_w = w_v - 2 * e_v
        f_sf = in_l * in_w
        c_sf = 4 * (e_v ** 2)
        p_sf = (l_v * w_v) - f_sf - c_sf
        return {
            "task_id": tid,
            "status": "valid",
            "zone1_sf": f_sf,
            "zone2_sf": p_sf,
            "zone3_sf": c_sf,
        }

    CHECK_FNS = {
        "mfg-nec220-kitchen-welder-demand": fn_check_nec_dem,
        "mfg-nec250-gec-egc-ground-size": fn_check_nec_gnd,
        "mfg-retaining-wall-geogrid-qty": fn_check_ret_wall,
        "mfg-roof-drain-scupper-ipc-calc": fn_check_roof_drn,
        "mfg-roof-uplift-zone-nail-calc": fn_check_roof_upl,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_sys_test(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["checks"], 1, 10000)
        ok_c = u.int_in(d["passed"], 0, 10000)
        crt = u.int_in(d["crit_fail"], 0, 10000)
        if any(v is None for v in (tot, ok_c, crt)) or ok_c + crt > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        bad = tot - ok_c
        bps = rhe(ok_c * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_checks": bad,
            "pass_bps": bps,
            "system_ready": (bad == 0) and (crt == 0),
        }

    def fn_check_maint_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["work_ord"], 1, 50000)
        don = u.int_in(d["closed_wo"], 0, 50000)
        lat = u.int_in(d["overdue_wo"], 0, 50000)
        if any(v is None for v in (tot, don, lat)) or don + lat > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        opn = tot - don
        bps = rhe(don * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "open_work_orders": opn,
            "closed_bps": bps,
            "backlog_clean": lat == 0,
        }

    def fn_check_parts_inv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        stk = u.int_in(d["on_hand"], 0, 100000)
        par = u.int_in(d["min_par"], 1, 100000)
        cst = u.int_in(d["unit_cost"], 1, 1000000)
        if any(v is None for v in (stk, par, cst)):
            return u.inv(tid, "bad_input")
        buy = par - stk if par > stk else 0
        ext = buy * cst
        return {
            "task_id": tid,
            "status": "valid",
            "reorder_qty": buy,
            "reorder_cost": ext,
            "needs_order": buy >= 1,
        }

    def fn_check_rep_bills(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mins = u.int_in(d["labor_min"], 1, 10000)
        rate = u.int_in(d["rate_hr"], 1000, 50000)
        prts = u.int_in(d["parts_cts"], 0, 10000000)
        if any(v is None for v in (mins, rate, prts)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        lab = rhe(mins * rate, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "labor_cents": lab,
            "total_bill_cents": lab + prts,
        }

    def fn_check_prog_copy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["blocks_n"], 1, 100000)
        ok_b = u.int_in(d["verified"], 0, 100000)
        err = u.int_in(d["crc_err"], 0, 100000)
        if any(v is None for v in (tot, ok_b, err)) or ok_b + err > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - (ok_b + err)
        bps = rhe(ok_b * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_blocks": rem,
            "verified_bps": bps,
            "flash_verified": (rem == 0) and (err == 0),
        }

    CHECK_FNS = {
        "onet-11628-test-new-they-working-order": fn_check_sys_test,
        "onet-11631-maintain-records-equipment-maintenance-repairs": fn_check_maint_rec,
        "onet-11633-maintain-parts-inventories-order-any": fn_check_parts_inv,
        "onet-11638-complete-repair-bills-shop-records": fn_check_rep_bills,
        "onet-11641-enter-computers-copy-programs-one": fn_check_prog_copy,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_spec_adj(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        nom = u.int_in(d["nom_um"], 100, 1000000)
        act = u.int_in(d["meas_um"], 100, 1000000)
        tol = u.int_in(d["tol_um"], 1, 50000)
        if any(v is None for v in (nom, act, tol)):
            return u.inv(tid, "bad_input")
        dif = act - nom
        mag = dif if dif >= 0 else -dif
        ok = mag <= tol
        return {
            "task_id": tid,
            "status": "valid",
            "offset_um": dif,
            "in_tolerance": ok,
            "needs_adjust": not ok,
        }

    def fn_check_eq_perf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        up = u.int_in(d["run_min"], 1, 500000)
        dn = u.int_in(d["down_min"], 0, 500000)
        ft = u.int_in(d["faults"], 0, 10000)
        if any(v is None for v in (up, dn, ft)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        bps = rhe(up * 10000, up + dn)
        mtbf = up if ft == 0 else rhe(up, ft)
        return {
            "task_id": tid,
            "status": "valid",
            "availability_bps": bps,
            "mtbf_min": mtbf,
            "meets_sla": bps >= 9500,
        }

    def fn_check_vend_set(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cn = u.int_in(d["coins_cts"], 0, 10000000)
        bl = u.int_in(d["bills_cts"], 0, 10000000)
        rt = u.int_in(d["comm_bps"], 0, 5000)
        if any(v is None for v in (cn, bl, rt)) or cn + bl == 0:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        tot = cn + bl
        fee = rhe(tot * rt, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_cents": tot,
            "commission_cents": fee,
            "net_settle_cents": tot - fee,
        }

    def fn_check_tx_logs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["tx_count"], 1, 100000)
        mat = u.int_in(d["matched"], 0, 100000)
        not_n = u.int_in(d["notified"], 0, 100000)
        if any(v is None for v in (tot, mat, not_n)) or mat > tot or not_n > tot - mat:
            return u.inv(tid, "bad_input")
        err = tot - mat
        rem = err - not_n
        return {
            "task_id": tid,
            "status": "valid",
            "discrepancies": err,
            "unnotified_disc": rem,
            "logs_reconciled": rem == 0,
        }

    def fn_check_mach_mnt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["machines"], 1, 10000)
        don = u.int_in(d["serviced"], 0, 10000)
        fix = u.int_in(d["repairs"], 0, 50000)
        if any(v is None for v in (tot, don, fix)) or don > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - don
        bps = rhe(don * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unserviced_machines": gap,
            "serviced_bps": bps,
            "pm_complete": gap == 0,
        }

    CHECK_FNS = {
        "onet-11642-read-specifications-blueprints-charts-schematics": fn_check_spec_adj,
        "onet-11644-analyze-equipment-performance-records-assess": fn_check_eq_perf,
        "onet-13837-collect-coins-bills-machines-prepare": fn_check_vend_set,
        "onet-13843-record-transaction-forms-logs-notify": fn_check_tx_logs,
        "onet-13845-maintain-records-machine-maintenance-repair": fn_check_mach_mnt,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "CMU wall areas, lintels & rebar-cell spacing to block, mortar & grout CY": "mfg-cmu-masonry-mortar-grout-qty",
  "Landscape irrigation zone schedule to PVC pipe LF, valves, heads & 14AWG wire": "mfg-commercial-irrigation-takeoff",
  "Concrete wall height, pour rate (ft/hr) & temp to ACI 347 pressure & form ties": "mfg-concrete-formwork-tie-press",
  "Panel multi-wire branch circuit wiring table to handle-tie & neutral load QA": "mfg-mwbc-neutral-handle-tie-qa",
  "Conductor count, AWG & insulation (THHN/XHHW) to NEC Ch.9 <=40% conduit size": "mfg-nec-ch9-conduit-fill-size",
  "Commercial kitchen equipment / welder schedules to NEC 220.56 & 630 demand": "mfg-nec220-kitchen-welder-demand",
  "Service conductor size & feeder OCPD amps to NEC 250.66 GEC & 250.122 EGC": "mfg-nec250-gec-egc-ground-size",
  "Segmental retaining-wall profile LxH to block, geogrid layers & #57 gravel": "mfg-retaining-wall-geogrid-qty",
  "Roof tributary areas + 100-yr rainfall in/hr to IPC primary & scupper sizing": "mfg-roof-drain-scupper-ipc-calc",
  "Roof dimensions + ASCE edge zone width to Zone 1/2/3 fastener spacing BOM": "mfg-roof-uplift-zone-nail-calc",
  "Test new systems to ensure that they are in working order": "onet-11628-test-new-they-working-order",
  "Maintain records of equipment maintenance work or repairs": "onet-11631-maintain-records-equipment-maintenance-repairs",
  "Maintain parts inventories and order any additional parts needed for repairs": "onet-11633-maintain-parts-inventories-order-any",
  "Complete repair bills, shop records, time cards, or expense reports": "onet-11638-complete-repair-bills-shop-records",
  "Enter information into computers to copy programs from one electronic component to another or to draw, modify": "onet-11641-enter-computers-copy-programs-one",
  "Read specifications, such as blueprints, charts, or schematics, to determine machine settings or adjustments": "onet-11642-read-specifications-blueprints-charts-schematics",
  "Analyze equipment performance records to assess equipment functioning": "onet-11644-analyze-equipment-performance-records-assess",
  "Collect coins and bills from machines, prepare invoices, and settle accounts with concessionaires": "onet-13837-collect-coins-bills-machines-prepare",
  "Record transaction information on forms or logs, and notify designated personnel of discrepancies": "onet-13843-record-transaction-forms-logs-notify",
  "Maintain records of machine maintenance and repair": "onet-13845-maintain-records-machine-maintenance-repair"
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
