#!/usr/bin/env python3
"""Clean-room independent verifier for change-order-ledger."""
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

KEY_TO_TASK = {
  "change-order-ledger": "change-order-ledger",
  "concrete-yardage-takeoff": "concrete-yardage-takeoff",
  "construction-draw-tieout": "construction-draw-tieout",
  "drywall-paint-takeoff": "drywall-paint-takeoff",
  "flooring-tile-takeoff": "flooring-tile-takeoff",
  "framing-lumber-takeoff": "framing-lumber-takeoff",
  "hvac-btu-load-estimate": "hvac-btu-load-estimate",
  "mfg-3wk-lookahead-constraint-log": "mfg-3wk-lookahead-constraint-log",
  "mfg-811-utility-locate-ticket-qa": "mfg-811-utility-locate-ticket-qa",
  "mfg-aci-hot-cold-concrete-log": "mfg-aci-hot-cold-concrete-log",
  "mfg-acoustic-stc-iic-wall-bom": "mfg-acoustic-stc-iic-wall-bom",
  "mfg-act-ceiling-grid-tile-qty": "mfg-act-ceiling-grid-tile-qty",
  "mfg-allowance-contingency-ledger": "mfg-allowance-contingency-ledger",
  "mfg-apprentice-journeyman-ratio": "mfg-apprentice-journeyman-ratio",
  "mfg-asbestos-abatement-neg-air": "mfg-asbestos-abatement-neg-air",
  "mfg-ashrae15-refrig-line-rcl-qa": "mfg-ashrae15-refrig-line-rcl-qa",
  "mfg-ashrae621-rtu-oa-damper-qa": "mfg-ashrae621-rtu-oa-damper-qa",
  "mfg-asphalt-paving-tonnage-tack": "mfg-asphalt-paving-tonnage-tack",
  "mfg-ats-generator-load-shed-kw": "mfg-ats-generator-load-shed-kw",
  "mfg-attic-blown-batt-insul-qty": "mfg-attic-blown-batt-insul-qty"
}
REQ_FIELDS = {
  "change-order-ledger": [
    "contract_cents",
    "approved_cents",
    "completion_date",
    "approved_days"
  ],
  "concrete-yardage-takeoff": [
    "length_in",
    "width_in",
    "thickness_in",
    "waste_pct",
    "bag_lb"
  ],
  "construction-draw-tieout": [
    "rows",
    "retainage_bp"
  ],
  "drywall-paint-takeoff": [
    "length_in",
    "width_in",
    "height_in",
    "win_count",
    "win_w_in",
    "win_h_in",
    "door_count",
    "door_w_in",
    "door_h_in",
    "waste_pct",
    "coats",
    "coverage_sqft"
  ],
  "flooring-tile-takeoff": [
    "rooms_sqft",
    "layout",
    "box_coverage_sqft",
    "price_cents_per_box"
  ],
  "framing-lumber-takeoff": [
    "wall_lengths_ft",
    "oc_spacing_in"
  ],
  "hvac-btu-load-estimate": [
    "room_sqft",
    "ceiling_ft",
    "r_value",
    "climate_zone"
  ],
  "mfg-3wk-lookahead-constraint-log": [
    "as_of",
    "activities"
  ],
  "mfg-811-utility-locate-ticket-qa": [
    "as_of",
    "tickets"
  ],
  "mfg-aci-hot-cold-concrete-log": [
    "batches"
  ],
  "mfg-acoustic-stc-iic-wall-bom": [
    "length_ft",
    "height_ft"
  ],
  "mfg-act-ceiling-grid-tile-qty": [
    "length_ft",
    "width_ft"
  ],
  "mfg-allowance-contingency-ledger": [
    "allowance_cents",
    "contingency_cents",
    "releases_cents",
    "underrun_cents"
  ],
  "mfg-apprentice-journeyman-ratio": [
    "trade",
    "shift",
    "apprentice_hours",
    "journeyman_hours",
    "max_ratio_bp"
  ],
  "mfg-asbestos-abatement-neg-air": [
    "length_ft",
    "width_ft",
    "height_ft",
    "hepa_cfm",
    "num_units",
    "pressure_cinwg",
    "clearance_hundredths_fcc",
    "manifest_ok"
  ],
  "mfg-ashrae15-refrig-line-rcl-qa": [
    "refrigerant",
    "charge_oz",
    "room_cuft",
    "liquid_psi",
    "suction_psi"
  ],
  "mfg-ashrae621-rtu-oa-damper-qa": [
    "zones_json",
    "rtu_oa_cfm",
    "supply_cfm",
    "return_cfm"
  ],
  "mfg-asphalt-paving-tonnage-tack": [
    "area_sqft",
    "binder_in",
    "surface_in",
    "waste_pct",
    "tack_gal_per_100sqyd",
    "stalls"
  ],
  "mfg-ats-generator-load-shed-kw": [
    "art700_kw",
    "art701_kw",
    "art702_kw",
    "genset_kw",
    "motor_surge_kva",
    "shed_step1_kw",
    "shed_step2_kw"
  ],
  "mfg-attic-blown-batt-insul-qty": [
    "target_r",
    "blown_sqft",
    "batt_sqft",
    "installed_bags"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "change-order-ledger": [
    "approved_cents",
    "approved_days",
    "completion_date",
    "contract_cents",
    "pending_cents"
  ],
  "concrete-yardage-takeoff": [
    "bag_lb",
    "length_in",
    "thickness_in",
    "waste_pct",
    "width_in"
  ],
  "construction-draw-tieout": [
    "retainage_bp",
    "rows",
    "rows_csv"
  ],
  "drywall-paint-takeoff": [
    "coats",
    "coverage_sqft",
    "door_count",
    "door_h_in",
    "door_w_in",
    "height_in",
    "length_in",
    "waste_pct",
    "width_in",
    "win_count",
    "win_h_in",
    "win_w_in"
  ],
  "flooring-tile-takeoff": [
    "box_coverage_sqft",
    "layout",
    "price_cents_per_box",
    "rooms_sqft"
  ],
  "framing-lumber-takeoff": [
    "oc_spacing_in",
    "opening_widths_in",
    "wall_lengths_ft",
    "waste_pct"
  ],
  "hvac-btu-load-estimate": [
    "ceiling_ft",
    "climate_zone",
    "r_value",
    "room_sqft"
  ],
  "mfg-3wk-lookahead-constraint-log": [
    "activities",
    "as_of",
    "materials",
    "rfis",
    "submittals"
  ],
  "mfg-811-utility-locate-ticket-qa": [
    "as_of",
    "tickets"
  ],
  "mfg-aci-hot-cold-concrete-log": [
    "batches"
  ],
  "mfg-acoustic-stc-iic-wall-bom": [
    "height_ft",
    "length_ft",
    "putty_pads",
    "rc_type"
  ],
  "mfg-act-ceiling-grid-tile-qty": [
    "length_ft",
    "tile_type",
    "width_ft"
  ],
  "mfg-allowance-contingency-ledger": [
    "allowance_cents",
    "contingency_cents",
    "releases_cents",
    "underrun_cents"
  ],
  "mfg-apprentice-journeyman-ratio": [
    "apprentice_hours",
    "journeyman_hours",
    "max_ratio_bp",
    "shift",
    "trade"
  ],
  "mfg-asbestos-abatement-neg-air": [
    "clearance_hundredths_fcc",
    "height_ft",
    "hepa_cfm",
    "length_ft",
    "manifest_ok",
    "num_units",
    "pressure_cinwg",
    "width_ft"
  ],
  "mfg-ashrae15-refrig-line-rcl-qa": [
    "charge_oz",
    "liquid_psi",
    "refrigerant",
    "room_cuft",
    "suction_psi"
  ],
  "mfg-ashrae621-rtu-oa-damper-qa": [
    "return_cfm",
    "rtu_oa_cfm",
    "supply_cfm",
    "zones_csv",
    "zones_json"
  ],
  "mfg-asphalt-paving-tonnage-tack": [
    "area_sqft",
    "binder_in",
    "stalls",
    "surface_in",
    "tack_gal_per_100sqyd",
    "waste_pct"
  ],
  "mfg-ats-generator-load-shed-kw": [
    "art700_kw",
    "art701_kw",
    "art702_kw",
    "genset_kw",
    "motor_surge_kva",
    "shed_step1_kw",
    "shed_step2_kw"
  ],
  "mfg-attic-blown-batt-insul-qty": [
    "batt_sqft",
    "blown_sqft",
    "installed_bags",
    "target_r"
  ]
}.items()}
CSV_MODES = {
  "construction-draw-tieout": [
    "rows",
    "rows_csv"
  ],
  "mfg-ashrae621-rtu-oa-damper-qa": [
    "zones_json",
    "zones_csv"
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
        return _H.need(tid, list(req))
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k != jf and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_change_order(tid, d, u):
        import datetime

        orig = u.int_in(d.get("contract_cents"), 0, 10**12)
        if orig is None:
            return u.inv(tid, "bad_int")
        ar = d.get("approved_cents")
        if type(ar) is not list or len(ar) > 100:
            return u.inv(tid, "bad_list")
        approved = []
        for item in ar:
            n = u.int_in(item, 0, 10**12)
            if n is None:
                return u.inv(tid, "bad_int")
            approved.append(n)
        if "pending_cents" in d:
            pr = d.get("pending_cents")
            if type(pr) is not list or len(pr) > 100:
                return u.inv(tid, "bad_list")
            pending = []
            for item in pr:
                n = u.int_in(item, 0, 10**12)
                if n is None:
                    return u.inv(tid, "bad_int")
                pending.append(n)
        else:
            pending = []
        start = u.parse_date(d.get("completion_date"))
        if start is None:
            return u.inv(tid, "bad_date")
        delay = u.int_in(d.get("approved_days"), 0, 3650)
        if delay is None:
            return u.inv(tid, "bad_int")
        a_tot = 0
        for n in approved:
            a_tot += n
        p_tot = 0
        for n in pending:
            p_tot += n
        end = start + datetime.timedelta(days=delay)
        return {
            "task_id": tid,
            "status": "valid",
            "original_contract_cents": orig,
            "approved_total_cents": a_tot,
            "pending_total_cents": p_tot,
            "revised_contract_cents": orig + a_tot,
            "projected_contract_cents": orig + a_tot + p_tot,
            "approved_days": delay,
            "revised_completion_date": end.isoformat(),
        }

    def fn_check_concrete_yd(tid, d, u):
        ln = u.int_in(d.get("length_in"), 1, 50000)
        if ln is None:
            return u.inv(tid, "bad_int")
        wd = u.int_in(d.get("width_in"), 1, 50000)
        if wd is None:
            return u.inv(tid, "bad_int")
        th = u.int_in(d.get("thickness_in"), 1, 600)
        if th is None:
            return u.inv(tid, "bad_int")
        wp = u.int_in(d.get("waste_pct"), 0, 100)
        if wp is None:
            return u.inv(tid, "bad_int")
        bl = d.get("bag_lb")
        if type(bl) is not int or bl not in (60, 80):
            return u.inv(tid, "bad_bag")
        raw = ln * wd * th
        top = raw * (100 + wp)
        b60 = (top + 77759) // 77760
        b80 = (top + 103679) // 103680
        return {
            "task_id": tid,
            "status": "valid",
            "raw_cubic_inches": raw,
            "adjusted_cubic_inches": u.div_he(top, 100),
            "adjusted_cubic_feet": u.div_he(top, 172800),
            "adjusted_cubic_yards": u.div_he(top, 4665600),
            "half_yard_units": (top + 2332799) // 2332800,
            "bag_lb": bl,
            "bags_60lb": b60,
            "bags_80lb": b80,
            "bags_selected": b60 if bl == 60 else b80,
        }

    def fn_check_draw_tieout(tid, d, u):
        bp = u.int_in(d.get("retainage_bp"), 0, 10000)
        if bp is None:
            return u.inv(tid, "bad_int")
        hdr = ("item", "scheduled_cents", "prev_cents", "current_cents", "approved")
        rows = []
        if "rows_csv" in d:
            cells_list = u.parse_csv(d.get("rows_csv"), hdr, 50)
            if cells_list is None:
                return u.inv(tid, "bad_csv")
            for cells in cells_list:
                item = u.str_id(cells[0], 80)
                sch = u.csv_int(cells[1], 0, 10**12)
                prv = u.csv_int(cells[2], 0, 10**12)
                cur = u.csv_int(cells[3], 0, 10**12)
                ok = u.csv_bool(cells[4])
                if item is None or sch is None or prv is None or cur is None or ok is None:
                    return u.inv(tid, "bad_row")
                rows.append((item, sch, prv, cur, ok))
        else:
            jrows = d.get("rows")
            if type(jrows) is not list or not (1 <= len(jrows) <= 50):
                return u.inv(tid, "bad_row")
            keys = {"item", "scheduled_cents", "prev_cents", "current_cents", "approved"}
            for row in jrows:
                if type(row) is not dict or set(row.keys()) != keys:
                    return u.inv(tid, "bad_row")
                item = u.str_id(row.get("item"), 80)
                sch = u.int_in(row.get("scheduled_cents"), 0, 10**12)
                prv = u.int_in(row.get("prev_cents"), 0, 10**12)
                cur = u.int_in(row.get("current_cents"), 0, 10**12)
                ok = row.get("approved")
                if item is None or sch is None or prv is None or cur is None or type(ok) is not bool:
                    return u.inv(tid, "bad_row")
                rows.append((item, sch, prv, cur, ok))
        out = []
        ts = tp = tc = 0
        tr = td = 0
        approved_count = 0
        for item, sch, prv, cur, ok in rows:
            done = prv + cur
            if done > sch:
                return u.inv(tid, "over_billed")
            pct = 0 if sch == 0 else u.div_he(done * 10000, sch)
            rhold = u.div_he(cur * bp, 10000)
            pay = cur - rhold
            out.append({
                "item": item,
                "scheduled_cents": sch,
                "previous_cents": prv,
                "current_cents": cur,
                "completed_cents": done,
                "percent_complete_bp": pct,
                "retainage_cents": rhold,
                "payment_due_cents": pay,
                "approved": ok,
            })
            if ok:
                approved_count += 1
                ts += sch
                tp += prv
                tc += cur
                tr += rhold
                td += pay
        tot_done = tp + tc
        tot_pct = 0 if ts == 0 else u.div_he(tot_done * 10000, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "retainage_bp": bp,
            "row_count": len(rows),
            "approved_row_count": approved_count,
            "scheduled_total_cents": ts,
            "previous_total_cents": tp,
            "current_total_cents": tc,
            "completed_total_cents": tot_done,
            "percent_complete_bp": tot_pct,
            "retainage_cents": tr,
            "current_payment_due_cents": td,
            "lines": out,
        }

    def fn_check_drywall_paint(tid, d, u):
        ln = u.int_in(d.get("length_in"), 1, 5000)
        if ln is None:
            return u.inv(tid, "bad_int")
        wd = u.int_in(d.get("width_in"), 1, 5000)
        if wd is None:
            return u.inv(tid, "bad_int")
        ht = u.int_in(d.get("height_in"), 1, 500)
        if ht is None:
            return u.inv(tid, "bad_int")
        wcn = u.int_in(d.get("win_count"), 0, 100)
        if wcn is None:
            return u.inv(tid, "bad_int")
        wwi = u.int_in(d.get("win_w_in"), 1, 1000)
        if wwi is None:
            return u.inv(tid, "bad_int")
        whi = u.int_in(d.get("win_h_in"), 1, 1000)
        if whi is None:
            return u.inv(tid, "bad_int")
        dcn = u.int_in(d.get("door_count"), 0, 100)
        if dcn is None:
            return u.inv(tid, "bad_int")
        dwi = u.int_in(d.get("door_w_in"), 1, 1000)
        if dwi is None:
            return u.inv(tid, "bad_int")
        dhi = u.int_in(d.get("door_h_in"), 1, 1000)
        if dhi is None:
            return u.inv(tid, "bad_int")
        wp = u.int_in(d.get("waste_pct"), 0, 100)
        if wp is None:
            return u.inv(tid, "bad_int")
        ct = u.int_in(d.get("coats"), 1, 10)
        if ct is None:
            return u.inv(tid, "bad_int")
        cv = u.int_in(d.get("coverage_sqft"), 50, 5000)
        if cv is None:
            return u.inv(tid, "bad_int")
        gross = 2 * (ln + wd) * ht
        holes = wcn * wwi * whi + dcn * dwi * dhi
        if holes >= gross:
            return u.inv(tid, "bad_open")
        walls = gross - holes
        ceil = ln * wd
        area = walls + ceil
        snum = area * (100 + wp)
        sheet_count = (snum + 460799) // 460800
        pnum = area * ct
        pden = 144 * cv
        gal = (pnum + pden - 1) // pden
        return {
            "task_id": tid,
            "status": "valid",
            "gross_wall_sqft": u.div_he(gross, 144),
            "opening_deduct_sqft": u.div_he(holes, 144),
            "net_wall_sqft": u.div_he(walls, 144),
            "ceiling_sqft": u.div_he(ceil, 144),
            "total_sqft": u.div_he(area, 144),
            "waste_pct": wp,
            "drywall_sheets": sheet_count,
            "paint_coats": ct,
            "paint_gallons": gal,
        }

    def fn_check_flooring_tile(tid, d, u):
        raw_rooms = d.get("rooms_sqft")
        if type(raw_rooms) is not list or not (1 <= len(raw_rooms) <= 100):
            return u.inv(tid, "bad_list")
        vals = []
        for x in raw_rooms:
            n = u.int_in(x, 1, 1000000)
            if n is None:
                return u.inv(tid, "bad_int")
            vals.append(n)
        lay = u.str_id(d.get("layout"), 20)
        if lay not in ("straight", "diagonal"):
            return u.inv(tid, "bad_layout")
        coverage = u.int_in(d.get("box_coverage_sqft"), 1, 10000)
        if coverage is None:
            return u.inv(tid, "bad_int")
        unit_price = u.int_in(d.get("price_cents_per_box"), 0, 10**12)
        if unit_price is None:
            return u.inv(tid, "bad_int")
        area = 0
        for n in vals:
            area += n
        bp = 1000 if lay == "straight" else 1500
        pct = 10 if lay == "straight" else 15
        top = area * (10000 + bp)
        bottom = 10000 * coverage
        box_count = (top + bottom - 1) // bottom
        return {
            "task_id": tid,
            "status": "valid",
            "room_count": len(vals),
            "total_sqft": area,
            "layout": lay,
            "waste_pct": pct,
            "adjusted_sqft": u.div_he(top, 10000),
            "box_coverage_sqft": coverage,
            "boxes": box_count,
            "price_cents_per_box": unit_price,
            "total_cost_cents": box_count * unit_price,
        }

    CHECK_FNS = {
        "change-order-ledger": fn_check_change_order,
        "concrete-yardage-takeoff": fn_check_concrete_yd,
        "construction-draw-tieout": fn_check_draw_tieout,
        "drywall-paint-takeoff": fn_check_drywall_paint,
        "flooring-tile-takeoff": fn_check_flooring_tile,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_framing_lumber_takeoff(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = []
        if "wall_lengths_ft" not in d or d.get("wall_lengths_ft") is None:
            miss.append("wall_lengths_ft")
        if "oc_spacing_in" not in d or d.get("oc_spacing_in") is None:
            miss.append("oc_spacing_in")
        if miss:
            return u.need(tid, miss)
        walls = d["wall_lengths_ft"]
        if not isinstance(walls, list):
            return u.inv(tid, "bad_type")
        if len(walls) == 0 or len(walls) > 50:
            return u.inv(tid, "bad_value")
        clean_walls = []
        for x in walls:
            if type(x) is not int:
                return u.inv(tid, "bad_item")
            iv = u.int_in(x, 1, 1000)
            if iv is None:
                return u.inv(tid, "bad_value")
            clean_walls.append(iv)
        spacing = d["oc_spacing_in"]
        if type(spacing) is not int:
            return u.inv(tid, "bad_type")
        if spacing != 16 and spacing != 24:
            return u.inv(tid, "bad_value")
        openings = d.get("opening_widths_in")
        if openings is None:
            openings = []
        if not isinstance(openings, list):
            return u.inv(tid, "bad_type")
        if len(openings) > 50:
            return u.inv(tid, "bad_value")
        clean_openings = []
        for x in openings:
            if type(x) is not int:
                return u.inv(tid, "bad_item")
            iv = u.int_in(x, 1, 240)
            if iv is None:
                return u.inv(tid, "bad_value")
            clean_openings.append(iv)
        waste = d.get("waste_pct")
        if waste is None:
            waste = 10
        if type(waste) is not int:
            return u.inv(tid, "bad_type")
        waste_ok = u.int_in(waste, 0, 50)
        if waste_ok is None:
            return u.inv(tid, "bad_value")
        regular = sum((L * 12 + spacing - 1) // spacing + 1 for L in clean_walls)
        corners = 2 * len(clean_walls)
        kings = 2 * len(clean_openings)
        jacks = kings
        studs = regular + corners + kings + jacks
        plate_lf = 2 * sum(clean_walls)
        header_in = sum(w + 6 for w in clean_openings)
        subtotal = (
            u.div_he(studs * 8 * 7, 24)
            + u.div_he(plate_lf * 7, 24)
            + u.div_he(header_in * 37, 32)
        )
        board_feet = u.div_he(subtotal * (100 + waste_ok), 100)
        return {
            "task_id": tid, "status": "valid", "stud_count": studs,
            "regular_studs": regular, "corner_studs": corners,
            "king_studs": kings, "jack_studs": jacks, "plate_lf": plate_lf,
            "header_length_in": header_in, "subtotal_bf": subtotal, "board_feet": board_feet,
        }

    def fn_check_hvac_btu_load_estimate(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = []
        for k in ("room_sqft", "ceiling_ft", "r_value", "climate_zone"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        rooms = d["room_sqft"]
        if not isinstance(rooms, list):
            return u.inv(tid, "bad_type")
        if not (1 <= len(rooms) <= 50):
            return u.inv(tid, "bad_value")
        clean_rooms = []
        for x in rooms:
            if type(x) is not int:
                return u.inv(tid, "bad_item")
            iv = u.int_in(x, 1, 100000)
            if iv is None:
                return u.inv(tid, "bad_value")
            clean_rooms.append(iv)
        ceil = d["ceiling_ft"]
        if type(ceil) is not int:
            return u.inv(tid, "bad_type")
        ceil_v = u.int_in(ceil, 6, 20)
        if ceil_v is None:
            return u.inv(tid, "bad_value")
        r = d["r_value"]
        if type(r) is not int:
            return u.inv(tid, "bad_type")
        r_v = u.int_in(r, 0, 100)
        if r_v is None:
            return u.inv(tid, "bad_value")
        zone = d["climate_zone"]
        if type(zone) is not int:
            return u.inv(tid, "bad_type")
        z_v = u.int_in(zone, 1, 8)
        if z_v is None:
            return u.inv(tid, "bad_value")
        factor = 100
        if r_v >= 30:
            factor = 70
        elif r_v >= 19:
            factor = 80
        elif r_v >= 13:
            factor = 90
        table = []
        total_h = 0
        total_c = 0
        for sq in clean_rooms:
            h0 = u.div_he(sq * (50 - z_v * 4) * ceil_v, 8)
            h = u.div_he(h0 * factor, 100)
            c0 = u.div_he(sq * (20 + z_v * 3) * ceil_v, 8)
            c = u.div_he(c0 * factor, 100)
            table.append({"heating_btu": h, "cooling_btu": c})
            total_h += h
            total_c += c
        if total_h <= 0 or total_c <= 0:
            return u.inv(tid, "bad_value")
        return {
            "task_id": tid, "status": "valid", "rooms": table,
            "total_heating_btu": total_h, "total_cooling_btu": total_c,
            "tonnage": u.div_he(total_c, 12000), "room_count": len(clean_rooms),
        }

    def fn_check_mfg_3wk_lookahead_constraint_log(tid, d, u):
        import datetime

        if not isinstance(d, dict):
            d = {}
        miss = []
        if "as_of" not in d or d.get("as_of") is None:
            miss.append("as_of")
        if "activities" not in d or d.get("activities") is None:
            miss.append("activities")
        if miss:
            return u.need(tid, miss)
        as_of_s = d["as_of"]
        if type(as_of_s) is not str:
            return u.inv(tid, "bad_type")
        as_of = u.parse_date(as_of_s)
        if as_of is None:
            return u.inv(tid, "bad_date")
        acts = d["activities"]
        if not isinstance(acts, list):
            return u.inv(tid, "bad_type")
        if len(acts) > 50:
            return u.inv(tid, "bad_value")
        parsed_acts = []
        for item in acts:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            if "id" not in item or item.get("id") is None:
                return u.inv(tid, "bad_item")
            if "start" not in item or item.get("start") is None:
                return u.inv(tid, "bad_item")
            if "end" not in item or item.get("end") is None:
                return u.inv(tid, "bad_item")
            aid = item["id"]
            ss = item["start"]
            ee = item["end"]
            if type(aid) is not str or type(ss) is not str or type(ee) is not str:
                return u.inv(tid, "bad_item")
            aid2 = u.str_id(aid)
            sd = u.parse_date(ss)
            ed = u.parse_date(ee)
            if aid2 is None or sd is None or ed is None or ed < sd:
                return u.inv(tid, "bad_item")
            parsed_acts.append((aid2, sd, ed))
        rfis = d.get("rfis", [])
        if rfis is None:
            rfis = []
        if not isinstance(rfis, list):
            return u.inv(tid, "bad_type")
        if len(rfis) > 50:
            return u.inv(tid, "bad_value")
        open_rfis = []
        for item in rfis:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            a = item.get("activity")
            st = item.get("status")
            if type(a) is not str or type(st) is not str:
                return u.inv(tid, "bad_item")
            a2 = u.str_id(a)
            if a2 is None or (st != "open" and st != "closed"):
                return u.inv(tid, "bad_item")
            if st == "open":
                open_rfis.append(a2)
        subs = d.get("submittals", [])
        if subs is None:
            subs = []
        if not isinstance(subs, list):
            return u.inv(tid, "bad_type")
        if len(subs) > 50:
            return u.inv(tid, "bad_value")
        pending_subs = []
        for item in subs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            a = item.get("activity")
            st = item.get("status")
            if type(a) is not str or type(st) is not str:
                return u.inv(tid, "bad_item")
            a2 = u.str_id(a)
            if a2 is None or (st != "approved" and st != "pending"):
                return u.inv(tid, "bad_item")
            if st == "pending":
                pending_subs.append(a2)
        mats = d.get("materials", [])
        if mats is None:
            mats = []
        if not isinstance(mats, list):
            return u.inv(tid, "bad_type")
        if len(mats) > 50:
            return u.inv(tid, "bad_value")
        mat_max = {}
        for item in mats:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            a = item.get("activity")
            eta_s = item.get("eta")
            if type(a) is not str or type(eta_s) is not str:
                return u.inv(tid, "bad_item")
            a2 = u.str_id(a)
            eta = u.parse_date(eta_s)
            if a2 is None or eta is None:
                return u.inv(tid, "bad_item")
            if a2 not in mat_max or eta > mat_max[a2]:
                mat_max[a2] = eta
        window_end = as_of + datetime.timedelta(days=21)
        in_window = [a for a in parsed_acts if a[1] <= window_end and a[2] >= as_of]
        open_set = set(open_rfis)
        pend_set = set(pending_subs)
        blockers = []
        for aid, sd, ed in in_window:
            if aid in open_set:
                blockers.append(aid + ":rfi")
            if aid in pend_set:
                blockers.append(aid + ":submittal")
            if aid in mat_max and mat_max[aid] > sd:
                blockers.append(aid + ":material")
        blockers = sorted(set(blockers))
        return {
            "task_id": tid, "status": "valid", "window_end": window_end.isoformat(),
            "activities_in_window": len(in_window), "blockers": blockers,
            "blocker_count": len(blockers), "ready": len(blockers) == 0,
        }

    def fn_check_mfg_811_utility_locate_ticket_qa(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = []
        if "as_of" not in d or d.get("as_of") is None:
            miss.append("as_of")
        if "tickets" not in d or d.get("tickets") is None:
            miss.append("tickets")
        if miss:
            return u.need(tid, miss)
        as_of_s = d["as_of"]
        if type(as_of_s) is not str:
            return u.inv(tid, "bad_type")
        as_of = u.parse_date(as_of_s)
        if as_of is None:
            return u.inv(tid, "bad_date")
        tix = d["tickets"]
        if not isinstance(tix, list):
            return u.inv(tid, "bad_type")
        if len(tix) == 0 or len(tix) > 50:
            return u.inv(tid, "bad_value")
        out = []
        flags = []
        ok_all = True
        for item in tix:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            for k in ("ticket", "start", "expires", "notified", "responded"):
                if k not in item or item.get(k) is None:
                    return u.inv(tid, "bad_item")
            t = item["ticket"]
            ss = item["start"]
            ee = item["expires"]
            if type(t) is not str or type(ss) is not str or type(ee) is not str:
                return u.inv(tid, "bad_item")
            t2 = u.str_id(t)
            sd = u.parse_date(ss)
            ed = u.parse_date(ee)
            if t2 is None or sd is None or ed is None or ed < sd:
                return u.inv(tid, "bad_item")
            notified = item["notified"]
            responded = item["responded"]
            if not isinstance(notified, list) or not isinstance(responded, list):
                return u.inv(tid, "bad_item")
            if len(notified) > 50 or len(responded) > 50:
                return u.inv(tid, "bad_value")
            nlist = []
            rlist = []
            for x in notified:
                if type(x) is not str:
                    return u.inv(tid, "bad_item")
                sx = u.str_id(x)
                if sx is None:
                    return u.inv(tid, "bad_item")
                nlist.append(sx)
            for x in responded:
                if type(x) is not str:
                    return u.inv(tid, "bad_item")
                sx = u.str_id(x)
                if sx is None:
                    return u.inv(tid, "bad_item")
                rlist.append(sx)
            exc = item.get("excavating", False)
            if exc is None:
                exc = False
            if type(exc) is not bool:
                return u.inv(tid, "bad_item")
            tz = item.get("tolerance_zone", False)
            if tz is None:
                tz = False
            if type(tz) is not bool:
                return u.inv(tid, "bad_item")
            active = (sd <= as_of) and (as_of <= ed)
            nset = set(nlist)
            rset = set(rlist)
            all_clear = len(nset) > 0 and nset.issubset(rset)
            if not active:
                flags.append(t2 + ":expired")
            if not all_clear:
                flags.append(t2 + ":no_response")
            if tz:
                flags.append(t2 + ":hand_dig")
            if not (active and all_clear):
                ok_all = False
            out.append({"ticket": t2, "active": active, "all_clear": all_clear, "hand_dig_required": tz})
        flags = sorted(set(flags))
        return {
            "task_id": tid, "status": "valid", "tickets": out,
            "ok": ok_all, "flags": flags, "flag_count": len(flags),
        }

    def fn_check_mfg_aci_hot_cold_concrete_log(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        if "batches" not in d or d.get("batches") is None:
            return u.need(tid, ["batches"])
        batches = d["batches"]
        if not isinstance(batches, list):
            return u.inv(tid, "bad_type")
        if len(batches) == 0 or len(batches) > 50:
            return u.inv(tid, "bad_value")
        out = []
        all_flags = []
        for idx, item in enumerate(batches):
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            for k in ("mix_f", "ambient_f", "wind_mph", "rh_pct"):
                if k not in item or item.get(k) is None:
                    return u.inv(tid, "bad_item")
            vals = {}
            for k, lo, hi in (("mix_f", -50, 150), ("ambient_f", -50, 150), ("wind_mph", 0, 100), ("rh_pct", 0, 100)):
                v = item[k]
                if type(v) is not int:
                    return u.inv(tid, "bad_item")
                iv = u.int_in(v, lo, hi)
                if iv is None:
                    return u.inv(tid, "bad_value")
                vals[k] = iv
            bl = item.get("blanket", False)
            if bl is None:
                bl = False
            if type(bl) is not bool:
                return u.inv(tid, "bad_item")
            mf = vals["mix_f"]
            af = vals["ambient_f"]
            wm = vals["wind_mph"]
            rh = vals["rh_pct"]
            bflags = []
            if mf > 95:
                bflags.append("hot_critical")
            elif mf > 90:
                bflags.append("hot")
            if mf < 50:
                bflags.append("cold_critical")
            elif mf < 55:
                bflags.append("cold")
            ev = u.div_he((mf + af) * (wm + 10) * (100 - rh), 10000)
            if ev > 20:
                bflags.append("evap_high")
            if af < 40 and not bl:
                bflags.append("blanket_gap")
            all_flags.extend(bflags)
            out.append({"index": idx, "mix_f": mf, "evap_hundredths": ev, "flags": bflags})
        flags = sorted(set(all_flags))
        return {
            "task_id": tid, "status": "valid", "batches": out,
            "flags": flags, "flag_count": len(flags), "compliant": len(flags) == 0,
        }

    CHECK_FNS = {
        "framing-lumber-takeoff": fn_check_framing_lumber_takeoff,
        "hvac-btu-load-estimate": fn_check_hvac_btu_load_estimate,
        "mfg-3wk-lookahead-constraint-log": fn_check_mfg_3wk_lookahead_constraint_log,
        "mfg-811-utility-locate-ticket-qa": fn_check_mfg_811_utility_locate_ticket_qa,
        "mfg-aci-hot-cold-concrete-log": fn_check_mfg_aci_hot_cold_concrete_log,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_acoustic(tid, d, u):
        allowed = ("length_ft", "height_ft", "rc_type", "putty_pads")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        if "length_ft" not in d or "height_ft" not in d:
            return u.need(tid, [x for x in ("length_ft", "height_ft") if x not in d])
        L = u.int_in(d["length_ft"], 1, 2000)
        H = u.int_in(d["height_ft"], 1, 100)
        if L is None or H is None:
            return u.inv(tid, "bad_input")
        rc = d.get("rc_type", "rc1")
        if not isinstance(rc, str) or rc not in ("rc1", "rc2"):
            return u.inv(tid, "bad_input")
        if "putty_pads" in d:
            pads = u.int_in(d["putty_pads"], 0, 10000)
            if pads is None:
                return u.inv(tid, "bad_input")
        else:
            pads = (L - 1) // 8 + 1
        area = H * L
        rows = (H * 12 - 1) // 24 + 1
        ch_lf = rows * L
        pieces = (ch_lf - 1) // 12 + 1
        bags = (area - 1) // 64 + 1
        tubes = (2 * (L + H) - 1) // 30 + 1
        return {"task_id": tid, "status": "valid", "wall_area_sqft": area, "channel_rows": rows, "channel_lf": ch_lf,
                "channel_pieces": pieces, "batt_bags": bags, "sealant_tubes": tubes, "putty_pads": pads}

    def fn_check_ceiling(tid, d, u):
        allowed = ("length_ft", "width_ft", "tile_type")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        if "length_ft" not in d or "width_ft" not in d:
            return u.need(tid, [x for x in ("length_ft", "width_ft") if x not in d])
        L = u.int_in(d["length_ft"], 1, 500)
        W = u.int_in(d["width_ft"], 1, 500)
        if L is None or W is None:
            return u.inv(tid, "bad_input")
        tt = d.get("tile_type", "2x2")
        if not isinstance(tt, str) or tt not in ("2x2", "2x4"):
            return u.inv(tid, "bad_input")
        mrows = (W - 1) // 4 + 1
        mains = mrows * ((L - 1) // 12 + 1)
        c4 = mrows * ((L - 1) // 4 + 1)
        c2 = (mrows * ((L - 1) // 2 + 1)) if tt == "2x2" else 0
        perim = 2 * (L + W)
        sticks = (perim - 1) // 10 + 1
        ta = 4 if tt == "2x2" else 8
        tiles = (L * W - 1) // ta + 1
        per_carton = 12 if tt == "2x2" else 8
        cartons = (tiles - 1) // per_carton + 1
        return {"task_id": tid, "status": "valid", "main_tees_12ft": mains, "cross_tees_4ft": c4, "cross_tees_2ft": c2,
                "wall_angle_lf": perim, "wall_angle_sticks": sticks, "hanger_wires": c4, "tiles": tiles,
                "tile_cartons": cartons}

    def fn_check_allowance(tid, d, u):
        req = ("allowance_cents", "contingency_cents", "releases_cents", "underrun_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in req:
                return u.inv(tid, "bad_input")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        a = u.int_in(d["allowance_cents"], 0, 1000000000000)
        c = u.int_in(d["contingency_cents"], 0, 1000000000000)
        r = u.int_in(d["releases_cents"], 0, 1000000000000)
        un = u.int_in(d["underrun_cents"], 0, 1000000000000)
        if a is None or c is None or r is None or un is None:
            return u.inv(tid, "bad_input")
        if r > a or un > a - r:
            return u.inv(tid, "bad_input")
        unspent = a - r
        return {"task_id": tid, "status": "valid", "unspent_allowance_cents": unspent, "gmp_credit_cents": un,
                "gmp_combined_balance_cents": c + (unspent - un)}

    def fn_check_apprentice(tid, d, u):
        req = ("trade", "shift", "apprentice_hours", "journeyman_hours", "max_ratio_bp")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in req:
                return u.inv(tid, "bad_input")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        tr = d["trade"]
        sh = d["shift"]
        if not isinstance(tr, str) or tr not in ("electrical", "plumbing", "carpentry"):
            return u.inv(tid, "bad_input")
        if not isinstance(sh, str) or sh not in ("day", "night"):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["apprentice_hours"], 0, 10000)
        j = u.int_in(d["journeyman_hours"], 0, 10000)
        cap = u.int_in(d["max_ratio_bp"], 0, 10000)
        if a is None or j is None or cap is None or (j == 0 and a > 0):
            return u.inv(tid, "bad_input")
        allowed = cap * j // 10000
        ratio = 0 if j == 0 else u.div_he(a * 10000, j)
        return {"task_id": tid, "status": "valid", "ratio_bp": ratio, "allowed_apprentice_hours": allowed,
                "over_hours": max(0, a - allowed), "compliant": allowed >= a}

    def fn_check_asbestos(tid, d, u):
        req = ("length_ft", "width_ft", "height_ft", "hepa_cfm", "num_units", "pressure_cinwg", "clearance_hundredths_fcc", "manifest_ok")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in req:
                return u.inv(tid, "bad_input")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        L = u.int_in(d["length_ft"], 1, 1000)
        W = u.int_in(d["width_ft"], 1, 1000)
        H = u.int_in(d["height_ft"], 1, 1000)
        cfm = u.int_in(d["hepa_cfm"], 1, 1000000)
        n = u.int_in(d["num_units"], 1, 1000)
        pr = u.int_in(d["pressure_cinwg"], -1000, 0)
        cl = u.int_in(d["clearance_hundredths_fcc"], 0, 10000)
        mf = d["manifest_ok"]
        if not isinstance(mf, bool) or L is None or W is None or H is None or cfm is None or n is None or pr is None or cl is None:
            return u.inv(tid, "bad_input")
        vol = (L * W) * H
        total = n * cfm
        need_cfm = (vol - 1) // 15 + 1
        pop = pr <= -2
        cok = cl <= 1
        fok = total >= need_cfm
        return {"task_id": tid, "status": "valid", "volume_cuft": vol, "cfm_total": total, "required_cfm": need_cfm,
                "ach_floor": total * 60 // vol, "pressure_ok": pop, "clearance_ok": cok, "cfm_ok": fok,
                "manifest_ok": mf, "compliant": pop and cok and fok and mf}

    CHECK_FNS = {
        "mfg-acoustic-stc-iic-wall-bom": fn_check_acoustic,
        "mfg-act-ceiling-grid-tile-qty": fn_check_ceiling,
        "mfg-allowance-contingency-ledger": fn_check_allowance,
        "mfg-apprentice-journeyman-ratio": fn_check_apprentice,
        "mfg-asbestos-abatement-neg-air": fn_check_asbestos,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_ashrae15(tid, d, u):
        ref = u.str_id(d.get("refrigerant"), 16)
        if ref == "R-410A":
            rcl = 416
        elif ref == "R-32":
            rcl = 320
        elif ref == "R-454B":
            rcl = 208
        else:
            return u.inv(tid, "bad_ref")
        charge = u.int_in(d.get("charge_oz"), 1, 10000000)
        room = u.int_in(d.get("room_cuft"), 1, 10000000)
        liq = u.int_in(d.get("liquid_psi"), 0, 1000)
        suc = u.int_in(d.get("suction_psi"), 0, 1000)
        if charge is None or room is None or liq is None or suc is None:
            return u.inv(tid, "bad_field")
        per1000 = u.div_he(charge * 1000, room)
        rcl_ok = per1000 <= rcl
        line_ok = liq <= 6 and suc <= 3
        return {"task_id": tid, "status": "valid", "refrigerant": ref,
                "charge_oz_per_1000cuft": per1000, "rcl_limit_oz_per_1000cuft": rcl,
                "rcl_ok": rcl_ok, "line_ok": line_ok, "ok": rcl_ok and line_ok}

    def fn_check_ashrae621(tid, d, u):
        oa = u.int_in(d.get("rtu_oa_cfm"), 0, 100000)
        sup = u.int_in(d.get("supply_cfm"), 1, 100000)
        ret = u.int_in(d.get("return_cfm"), 0, 100000)
        if oa is None or sup is None or ret is None:
            return u.inv(tid, "bad_field")
        raw = d.get("zones_csv")
        parsed = []
        if raw is not None:
            rows = u.parse_csv(raw, ("zone", "people", "area_sqft", "critical"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                z = u.str_id(r[0], 40)
                p = u.csv_int(r[1], 0, 5000)
                a = u.csv_int(r[2], 0, 10000000)
                c = u.csv_bool(r[3])
                if z is None or p is None or a is None or c is None:
                    return u.inv(tid, "bad_rows")
                parsed.append((z, p, a, c))
        else:
            rz = d.get("zones_json")
            if type(rz) is not str or len(rz) > 65536:
                return u.inv(tid, "bad_rows")
            import json
            try:
                got = json.loads(rz)
            except Exception:
                return u.inv(tid, "bad_rows")
            if type(got) is not list or len(got) < 1 or len(got) > 50:
                return u.inv(tid, "bad_rows")
            for item in got:
                if type(item) is not list or len(item) != 4:
                    return u.inv(tid, "bad_rows")
                z = u.str_id(item[0], 40)
                p = u.int_in(item[1], 0, 5000)
                a = u.int_in(item[2], 0, 10000000)
                c = item[3]
                if type(c) is not bool or z is None or p is None or a is None:
                    return u.inv(tid, "bad_rows")
                parsed.append((z, p, a, c))
        total_people = 0
        total_area = 0
        max_all = 0
        max_crit = 0
        any_crit = False
        for z, p, a, c in parsed:
            vbz = p * 5 + u.div_he(a * 6, 100)
            total_people += p
            total_area += a
            if vbz > max_all:
                max_all = vbz
            if c:
                any_crit = True
                if vbz > max_crit:
                    max_crit = vbz
        req = max_crit if any_crit else max_all
        oa_ok = oa >= req
        airflow_ok = sup - ret >= oa
        return {"task_id": tid, "status": "valid", "zones": len(parsed),
                "total_people": total_people, "total_area_sqft": total_area,
                "required_oa_cfm": req, "measured_oa_cfm": oa,
                "oa_ok": oa_ok, "airflow_ok": airflow_ok, "ok": oa_ok and airflow_ok}

    def fn_check_asphalt(tid, d, u):
        area = u.int_in(d.get("area_sqft"), 1, 5000000)
        binder = u.int_in(d.get("binder_in"), 0, 24)
        surface = u.int_in(d.get("surface_in"), 0, 24)
        waste = u.int_in(d.get("waste_pct"), 0, 100)
        tack = u.int_in(d.get("tack_gal_per_100sqyd"), 0, 200)
        stalls = u.int_in(d.get("stalls"), 0, 10000)
        if area is None or binder is None or surface is None or waste is None or tack is None or stalls is None:
            return u.inv(tid, "bad_field")
        total_in = binder + surface
        if total_in <= 0:
            return u.inv(tid, "bad_field")
        sqyd = u.div_he(area, 9)
        base_lb = u.div_he(area * total_in * 110, 9)
        total_lb = u.div_he(base_lb * (100 + waste), 100)
        tons = u.div_he(total_lb, 2000)
        tack_gal = u.div_he(area * tack, 900)
        stripe_lf = stalls * 18
        return {"task_id": tid, "status": "valid", "area_sqyd": sqyd, "total_in": total_in,
                "total_lb": total_lb, "hma_tons": tons, "tack_gal": tack_gal,
                "stripe_lf": stripe_lf}

    def fn_check_ats(tid, d, u):
        a700 = u.int_in(d.get("art700_kw"), 0, 100000)
        a701 = u.int_in(d.get("art701_kw"), 0, 100000)
        a702 = u.int_in(d.get("art702_kw"), 0, 100000)
        gen = u.int_in(d.get("genset_kw"), 1, 1000000)
        surge = u.int_in(d.get("motor_surge_kva"), 0, 1000000)
        s1 = u.int_in(d.get("shed_step1_kw"), 0, 100000)
        s2 = u.int_in(d.get("shed_step2_kw"), 0, 100000)
        if a700 is None or a701 is None or a702 is None or gen is None or surge is None or s1 is None or s2 is None:
            return u.inv(tid, "bad_field")
        total = a700 + a701 + a702
        pri = a700 + a701
        gen_ok = pri <= gen
        surge_ok = surge <= gen
        shed_ok = s1 <= gen and s2 <= gen and s1 + s2 <= a702
        return {"task_id": tid, "status": "valid", "art700_kw": a700, "art701_kw": a701,
                "art702_kw": a702, "total_kw": total, "priority_kw": pri, "genset_kw": gen,
                "gen_ok": gen_ok, "surge_ok": surge_ok, "shed_ok": shed_ok,
                "ok": gen_ok and surge_ok and shed_ok}

    def fn_check_insul(tid, d, u):
        target = u.str_id(d.get("target_r"), 8)
        if target == "R-30":
            settled, per1000 = 10, 12
        elif target == "R-49":
            settled, per1000 = 16, 19
        elif target == "R-60":
            settled, per1000 = 20, 24
        else:
            return u.inv(tid, "bad_r")
        blown = u.int_in(d.get("blown_sqft"), 0, 1000000)
        batt = u.int_in(d.get("batt_sqft"), 0, 1000000)
        bags = u.int_in(d.get("installed_bags"), 0, 100000)
        if blown is None or batt is None or bags is None:
            return u.inv(tid, "bad_field")
        if blown + batt <= 0:
            return u.inv(tid, "bad_field")
        req_bags = (blown * per1000 + 999) // 1000
        rolls = (batt + 87) // 88
        bags_ok = bags >= req_bags
        return {"task_id": tid, "status": "valid", "target_r": target, "settled_in": settled,
                "bags_per_1000sqft": per1000, "required_bags": req_bags,
                "installed_bags": bags, "batt_rolls": rolls, "bags_ok": bags_ok,
                "ok": bags_ok}

    CHECK_FNS = {
        "mfg-ashrae15-refrig-line-rcl-qa": fn_check_ashrae15,
        "mfg-ashrae621-rtu-oa-damper-qa": fn_check_ashrae621,
        "mfg-asphalt-paving-tonnage-tack": fn_check_asphalt,
        "mfg-ats-generator-load-shed-kw": fn_check_ats,
        "mfg-attic-blown-batt-insul-qty": fn_check_insul,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
