#!/usr/bin/env python3
"""Deterministic renderer for mfg-baba-buy-america-cost-pct."""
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
  "mfg-baba-buy-america-cost-pct": "mfg-baba-buy-america-cost-pct",
  "mfg-bid-leveling-scope-normalize": "mfg-bid-leveling-scope-normalize",
  "mfg-blower-door-ach50-duct-cfm": "mfg-blower-door-ach50-duct-cfm",
  "mfg-brick-veneer-ties-weeps-qty": "mfg-brick-veneer-ties-weeps-qty",
  "mfg-cabinet-countertop-bom-check": "mfg-cabinet-countertop-bom-check",
  "mfg-concrete-maturity-degreedays": "mfg-concrete-maturity-degreedays",
  "mfg-concrete-sawcut-core-billing": "mfg-concrete-sawcut-core-billing",
  "mfg-conduit-bending-offset-math": "mfg-conduit-bending-offset-math",
  "mfg-confined-space-gas-log-qa": "mfg-confined-space-gas-log-qa",
  "mfg-cpm-forward-backward-float": "mfg-cpm-forward-backward-float",
  "mfg-crane-lift-chart-rigging-qa": "mfg-crane-lift-chart-rigging-qa",
  "mfg-csi-masterformat-cost-rollup": "mfg-csi-masterformat-cost-rollup",
  "mfg-curb-sidewalk-ada-mat-qty": "mfg-curb-sidewalk-ada-mat-qty",
  "mfg-curtainwall-mullion-glazing": "mfg-curtainwall-mullion-glazing",
  "mfg-cx-fpt-commissioning-log-qa": "mfg-cx-fpt-commissioning-log-qa",
  "mfg-epoxy-anchor-embed-gel-calc": "mfg-epoxy-anchor-embed-gel-calc",
  "mfg-epoxy-floor-coating-mvt-qa": "mfg-epoxy-floor-coating-mvt-qa",
  "mfg-equip-rental-week-month-opt": "mfg-equip-rental-week-month-opt",
  "mfg-evm-cpi-spi-eac-forecast": "mfg-evm-cpi-spi-eac-forecast",
  "mfg-fault-current-aic-point2pt": "mfg-fault-current-aic-point2pt"
}
REQ_FIELDS = {
  "mfg-baba-buy-america-cost-pct": [
    "steel_domestic_pct",
    "mfg_domestic_cents",
    "total_component_cents"
  ],
  "mfg-bid-leveling-scope-normalize": [
    "allow_cents"
  ],
  "mfg-blower-door-ach50-duct-cfm": [
    "cfm50",
    "conditioned_volume_cuft",
    "duct_cfm25",
    "conditioned_floor_area_sqft",
    "ach50_limit_x10",
    "duct_limit_x10"
  ],
  "mfg-brick-veneer-ties-weeps-qty": [
    "net_wall_area_sqft",
    "wall_length_lf",
    "brick_type"
  ],
  "mfg-cabinet-countertop-bom-check": [
    "wall_length_in",
    "cabinet_widths_sum_in",
    "fillers_in",
    "appliance_clearances_in",
    "counter_length_in",
    "counter_depth_in",
    "cabinet_count"
  ],
  "mfg-concrete-maturity-degreedays": [
    "t0_f",
    "gate_deg_hrs",
    "readings"
  ],
  "mfg-concrete-sawcut-core-billing": [
    "cuts",
    "cores",
    "saw_rate_cents",
    "core_rate_cents",
    "trip_min_cents"
  ],
  "mfg-conduit-bending-offset-math": [
    "offset_height_in",
    "angle_deg",
    "conduit_size",
    "stub_height_in"
  ],
  "mfg-confined-space-gas-log-qa": [
    "readings"
  ],
  "mfg-cpm-forward-backward-float": [
    "activities",
    "deps"
  ],
  "mfg-crane-lift-chart-rigging-qa": [
    "r",
    "it",
    "bl",
    "rg",
    "rc",
    "pct",
    "rad",
    "ma",
    "sb"
  ],
  "mfg-csi-masterformat-cost-rollup": [
    "r",
    "bid",
    "c1",
    "v1",
    "c2",
    "v2",
    "c3",
    "v3"
  ],
  "mfg-curb-sidewalk-ada-mat-qty": [
    "r",
    "cl",
    "cw",
    "ch",
    "wl",
    "ww",
    "rc"
  ],
  "mfg-curtainwall-mullion-glazing": [
    "r",
    "b",
    "l",
    "bw",
    "lh",
    "w1",
    "h1",
    "q1",
    "t1",
    "w2",
    "h2",
    "q2",
    "t2"
  ],
  "mfg-cx-fpt-commissioning-log-qa": [
    "r",
    "ts",
    "es",
    "fs",
    "fl",
    "tr",
    "ta"
  ],
  "mfg-epoxy-anchor-embed-gel-calc": [
    "hole_dia_mm",
    "anchor_dia_mm",
    "embed_mm",
    "holes",
    "temp_f",
    "cartridge_ml"
  ],
  "mfg-epoxy-floor-coating-mvt-qa": [
    "area_sqft",
    "mvt_lbs",
    "rh_pct",
    "coats",
    "coverage_sqft_per_kit"
  ],
  "mfg-equip-rental-week-month-opt": [
    "days",
    "daily_cents",
    "weekly_cents",
    "monthly_cents",
    "off_rent_days",
    "credit_cents_per_day",
    "billed_cents"
  ],
  "mfg-evm-cpi-spi-eac-forecast": [
    "rows"
  ],
  "mfg-fault-current-aic-point2pt": [
    "transformer_kva",
    "z_pct_bp",
    "secondary_v",
    "wire_size",
    "length_ft",
    "aic_ka_x10"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-baba-buy-america-cost-pct": [
    "mfg_domestic_cents",
    "steel_domestic_pct",
    "total_component_cents"
  ],
  "mfg-bid-leveling-scope-normalize": [
    "allow_cents",
    "bids_csv",
    "bids_json"
  ],
  "mfg-blower-door-ach50-duct-cfm": [
    "ach50_limit_x10",
    "cfm50",
    "conditioned_floor_area_sqft",
    "conditioned_volume_cuft",
    "duct_cfm25",
    "duct_limit_x10"
  ],
  "mfg-brick-veneer-ties-weeps-qty": [
    "brick_type",
    "net_wall_area_sqft",
    "wall_length_lf"
  ],
  "mfg-cabinet-countertop-bom-check": [
    "appliance_clearances_in",
    "cabinet_count",
    "cabinet_widths_sum_in",
    "counter_depth_in",
    "counter_length_in",
    "fillers_in",
    "wall_length_in"
  ],
  "mfg-concrete-maturity-degreedays": [
    "gate_deg_hrs",
    "readings",
    "readings_csv",
    "t0_f"
  ],
  "mfg-concrete-sawcut-core-billing": [
    "core_rate_cents",
    "cores",
    "cuts",
    "saw_rate_cents",
    "trip_min_cents"
  ],
  "mfg-conduit-bending-offset-math": [
    "angle_deg",
    "conduit_size",
    "offset_height_in",
    "stub_height_in"
  ],
  "mfg-confined-space-gas-log-qa": [
    "readings",
    "readings_csv"
  ],
  "mfg-cpm-forward-backward-float": [
    "activities",
    "deps"
  ],
  "mfg-crane-lift-chart-rigging-qa": [
    "bl",
    "it",
    "ma",
    "pct",
    "r",
    "rad",
    "rc",
    "rg",
    "sb"
  ],
  "mfg-csi-masterformat-cost-rollup": [
    "bid",
    "c1",
    "c2",
    "c3",
    "r",
    "v1",
    "v2",
    "v3"
  ],
  "mfg-curb-sidewalk-ada-mat-qty": [
    "ch",
    "cl",
    "cw",
    "r",
    "rc",
    "wl",
    "ww"
  ],
  "mfg-curtainwall-mullion-glazing": [
    "b",
    "bw",
    "h1",
    "h2",
    "l",
    "lh",
    "q1",
    "q2",
    "r",
    "t1",
    "t2",
    "w1",
    "w2"
  ],
  "mfg-cx-fpt-commissioning-log-qa": [
    "es",
    "fl",
    "fs",
    "r",
    "ta",
    "tr",
    "ts"
  ],
  "mfg-epoxy-anchor-embed-gel-calc": [
    "anchor_dia_mm",
    "cartridge_ml",
    "embed_mm",
    "hole_dia_mm",
    "holes",
    "temp_f"
  ],
  "mfg-epoxy-floor-coating-mvt-qa": [
    "area_sqft",
    "coats",
    "coverage_sqft_per_kit",
    "mvt_lbs",
    "rh_pct"
  ],
  "mfg-equip-rental-week-month-opt": [
    "billed_cents",
    "credit_cents_per_day",
    "daily_cents",
    "days",
    "monthly_cents",
    "off_rent_days",
    "weekly_cents"
  ],
  "mfg-evm-cpi-spi-eac-forecast": [
    "rows",
    "rows_csv"
  ],
  "mfg-fault-current-aic-point2pt": [
    "aic_ka_x10",
    "length_ft",
    "secondary_v",
    "transformer_kva",
    "wire_size",
    "z_pct_bp"
  ]
}.items()}
CSV_MODES = {
  "mfg-bid-leveling-scope-normalize": [
    "bids_json",
    "bids_csv"
  ],
  "mfg-concrete-maturity-degreedays": [
    "readings",
    "readings_csv"
  ],
  "mfg-confined-space-gas-log-qa": [
    "readings",
    "readings_csv"
  ],
  "mfg-evm-cpi-spi-eac-forecast": [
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
    def fn_render_baba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("steel_domestic_pct", "mfg_domestic_cents", "total_component_cents")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        steel = u.int_in(d.get("steel_domestic_pct"), 0, 100)
        mfg = u.int_in(d.get("mfg_domestic_cents"), 0, 1000000000000)
        total = u.int_in(d.get("total_component_cents"), 1, 1000000000000)
        if steel is None or mfg is None or total is None:
            return u.inv(tid, "bad_value")
        if steel != 100 or mfg > total or mfg * 100 < 55 * total:
            return u.inv(tid, "bad_value")
        share = u.div_he(mfg * 10000, total)
        return {"task_id": tid, "status": "valid", "steel_ok": True, "mfg_ok": True, "mfg_share_bps": share}

    def fn_render_bid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        miss = []
        a = d.get("allow_cents")
        if "allow_cents" not in d or a is None or a == "":
            miss.append("allow_cents")
        vj = d.get("bids_json")
        vc = d.get("bids_csv")
        hj = vj is not None and vj != ""
        hc = vc is not None and vc != ""
        if not hj and not hc:
            miss.append("bids_json")
        if miss:
            return u.need(tid, miss)
        allow = u.int_in(a, 0, 1000000000)
        if allow is None:
            return u.inv(tid, "bad_value")
        rows = []
        if hj:
            if not isinstance(vj, list) or len(vj) == 0 or len(vj) > 50:
                return u.inv(tid, "bad_value")
            for it in vj:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_value")
                bidder = u.str_id(it.get("bidder"))
                base = u.int_in(it.get("base"), 0, 1000000000000)
                alt = u.int_in(it.get("alt"), 0, 1000000000000)
                bond = u.int_in(it.get("bond"), 0, 1000000000000)
                m = it.get("missing")
                if bidder is None or base is None or alt is None or bond is None or not isinstance(m, bool):
                    return u.inv(tid, "bad_value")
                rows.append((bidder, base, m, alt, bond))
        else:
            if not isinstance(vc, str):
                return u.inv(tid, "bad_value")
            table = u.parse_csv(vc, ("bidder", "base", "missing", "alt", "bond"), max_rows=50)
            if table is None or len(table) == 0 or len(table) > 50:
                return u.inv(tid, "bad_value")
            for r in table:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_value")
                bidder = u.str_id(r[0])
                base = u.csv_int(r[1], 0, 1000000000000)
                m = u.csv_bool(r[2])
                alt = u.csv_int(r[3], 0, 1000000000000)
                bond = u.csv_int(r[4], 0, 1000000000000)
                if bidder is None or base is None or m is None or alt is None or bond is None:
                    return u.inv(tid, "bad_value")
                rows.append((bidder, base, m, alt, bond))
        seen = set()
        scored = []
        for bidder, base, m, alt, bond in rows:
            if bidder in seen:
                return u.inv(tid, "bad_value")
            seen.add(bidder)
            scored.append((base + (allow if m else 0) + alt + bond, bidder))
        scored.sort()
        return {"task_id": tid, "status": "valid", "winner": scored[0][1], "winner_total_cents": scored[0][0], "ranked": [{"bidder": b, "reconciled_cents": t} for t, b in scored]}

    def fn_render_ach(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("cfm50", "conditioned_volume_cuft", "duct_cfm25", "conditioned_floor_area_sqft", "ach50_limit_x10", "duct_limit_x10")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        cfm = u.int_in(d.get("cfm50"), 0, 1000000)
        vol = u.int_in(d.get("conditioned_volume_cuft"), 1, 100000000)
        duct = u.int_in(d.get("duct_cfm25"), 0, 1000000)
        cfa = u.int_in(d.get("conditioned_floor_area_sqft"), 1, 100000000)
        alim = u.int_in(d.get("ach50_limit_x10"), 1, 10000)
        dlim = u.int_in(d.get("duct_limit_x10"), 1, 10000)
        if cfm is None or vol is None or duct is None or cfa is None or alim is None or dlim is None:
            return u.inv(tid, "bad_value")
        ach = u.div_he(cfm * 600, vol)
        dp = u.div_he(duct * 1000, cfa)
        if ach > alim or dp > dlim:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "ach50_tenths": ach, "duct_cfm25_per_100sqft_tenths": dp, "ach50_ok": True, "duct_ok": True}

    def fn_render_brick(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("net_wall_area_sqft", "wall_length_lf", "brick_type")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        area = u.int_in(d.get("net_wall_area_sqft"), 1, 10000000)
        lf = u.int_in(d.get("wall_length_lf"), 1, 10000000)
        bt = u.str_id(d.get("brick_type"))
        if area is None or lf is None or bt is None or bt not in ("modular", "queen", "king"):
            return u.inv(tid, "bad_value")
        ratios = {"modular": 686, "queen": 576, "king": 461}
        ratio = ratios[bt]
        base = (area * ratio + 99) // 100
        bricks = (base * 105 + 99) // 100
        ties = (area * 144 + 255) // 256
        weeps = (lf * 12 + 23) // 24
        return {"task_id": tid, "status": "valid", "bricks": bricks, "ties": ties, "flashing_lf": lf, "weeps": weeps}

    def fn_render_cab(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("wall_length_in", "cabinet_widths_sum_in", "fillers_in", "appliance_clearances_in", "counter_length_in", "counter_depth_in", "cabinet_count")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        wall = u.int_in(d.get("wall_length_in"), 1, 1000000)
        widths = u.int_in(d.get("cabinet_widths_sum_in"), 0, 1000000)
        fill = u.int_in(d.get("fillers_in"), 0, 1000000)
        app = u.int_in(d.get("appliance_clearances_in"), 0, 1000000)
        clen = u.int_in(d.get("counter_length_in"), 1, 1000000)
        depth = u.int_in(d.get("counter_depth_in"), 1, 1000000)
        count = u.int_in(d.get("cabinet_count"), 1, 10000)
        if wall is None or widths is None or fill is None or app is None or clen is None or depth is None or count is None:
            return u.inv(tid, "bad_value")
        if wall != widths + fill + app or clen > wall:
            return u.inv(tid, "bad_value")
        sqft = u.div_he(clen * depth, 144)
        return {"task_id": tid, "status": "valid", "wall_ok": True, "countertop_sqft": sqft, "pulls_qty": count}

    RENDER_FNS = {
        "mfg-baba-buy-america-cost-pct": fn_render_baba,
        "mfg-bid-leveling-scope-normalize": fn_render_bid,
        "mfg-blower-door-ach50-duct-cfm": fn_render_ach,
        "mfg-brick-veneer-ties-weeps-qty": fn_render_brick,
        "mfg-cabinet-countertop-bom-check": fn_render_cab,
    }
    return RENDER_FNS


def _init_b1():
    def _maturity(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        t0 = u.int_in(d.get("t0_f"), -100, 200)
        gate = u.int_in(d.get("gate_deg_hrs"), 1, 1000000)
        has_json = "readings" in d
        has_csv = "readings_csv" in d
        if t0 is None or gate is None or has_json == has_csv:
            return u.inv(tid, "bad_value")
        temps = []
        if has_csv:
            rows = u.parse_csv(d.get("readings_csv"), ("hour", "temp_f"), 200)
            if rows is None or not rows:
                return u.inv(tid, "bad_value")
            for i, r in enumerate(rows):
                hour = u.csv_int(r[0], 1, 100000)
                temp = u.csv_int(r[1], -100, 300)
                if hour is None or temp is None or hour != i + 1:
                    return u.inv(tid, "bad_value")
                temps.append(temp)
        else:
            rows = d.get("readings")
            if type(rows) is not list or not rows or len(rows) > 200:
                return u.inv(tid, "bad_value")
            for i, r in enumerate(rows):
                if type(r) is not list or len(r) != 2:
                    return u.inv(tid, "bad_value")
                hour = u.int_in(r[0], 1, 100000)
                temp = u.int_in(r[1], -100, 300)
                if hour is None or temp is None or hour != i + 1:
                    return u.inv(tid, "bad_value")
                temps.append(temp)
        maturity = 0
        for t in temps:
            if t > t0:
                maturity += t - t0
        return {
            "task_id": tid,
            "status": "valid",
            "maturity_deg_hrs": maturity,
            "gate_deg_hrs": gate,
            "gate_passed": maturity >= gate,
            "sample_count": len(temps),
            "min_temp_f": min(temps),
            "max_temp_f": max(temps),
        }

    def render_maturity(tid, d, u):
        return _maturity(tid, d, u)

    def _sawcut(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        cuts = d.get("cuts")
        cores = d.get("cores")
        saw_rate = u.int_in(d.get("saw_rate_cents"), 0, 1000000000)
        core_rate = u.int_in(d.get("core_rate_cents"), 0, 1000000000)
        trip_min = u.int_in(d.get("trip_min_cents"), 0, 1000000000000)
        if (
            type(cuts) is not list
            or not cuts
            or len(cuts) > 100
            or type(cores) is not list
            or len(cores) > 100
            or saw_rate is None
            or core_rate is None
            or trip_min is None
        ):
            return u.inv(tid, "bad_value")
        inch_feet = 0
        for r in cuts:
            if type(r) is not list or len(r) != 2:
                return u.inv(tid, "bad_value")
            lf = u.int_in(r[0], 1, 100000)
            dep = u.int_in(r[1], 1, 1000)
            if lf is None or dep is None:
                return u.inv(tid, "bad_value")
            inch_feet += lf * dep
        core_inch_dia = 0
        for r in cores:
            if type(r) is not list or len(r) != 2:
                return u.inv(tid, "bad_value")
            dia = u.int_in(r[0], 1, 1000)
            dep = u.int_in(r[1], 1, 1000)
            if dia is None or dep is None:
                return u.inv(tid, "bad_value")
            core_inch_dia += dia * dep
        saw_cents = inch_feet * saw_rate
        core_cents = core_inch_dia * core_rate
        subtotal = saw_cents + core_cents
        trip_applied = subtotal < trip_min
        billed = trip_min if trip_applied else subtotal
        return {
            "task_id": tid,
            "status": "valid",
            "inch_feet": inch_feet,
            "core_inch_dia": core_inch_dia,
            "saw_cents": saw_cents,
            "core_cents": core_cents,
            "subtotal_cents": subtotal,
            "trip_min_applied": trip_applied,
            "billed_cents": billed,
        }

    def render_sawcut(tid, d, u):
        return _sawcut(tid, d, u)

    BEND_TABLE = {30: (2, 1, 1, 4), 45: (1414, 1000, 3, 8), 60: (1155, 1000, 1, 2)}

    DEDUCT_TABLE = {"1/2": 5, "3/4": 6, "1": 8, "1-1/4": 11, "1-1/2": 14, "2": 16}

    def _conduit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        offset = u.int_in(d.get("offset_height_in"), 1, 10000)
        angle = u.int_in(d.get("angle_deg"), 0, 360)
        size = u.str_id(d.get("conduit_size"), 10)
        stub = u.int_in(d.get("stub_height_in"), 1, 10000)
        if offset is None or angle is None or size is None or stub is None:
            return u.inv(tid, "bad_value")
        if angle not in BEND_TABLE or size not in DEDUCT_TABLE:
            return u.inv(tid, "bad_value")
        deduct = DEDUCT_TABLE[size]
        if stub <= deduct:
            return u.inv(tid, "bad_value")
        mn, md, sn, sd = BEND_TABLE[angle]
        spacing = u.div_he(offset * mn, md)
        shrink = u.div_he(offset * sn, sd)
        return {
            "task_id": tid,
            "status": "valid",
            "angle_deg": angle,
            "conduit_size": size,
            "offset_spacing_in": spacing,
            "shrink_in": shrink,
            "bender_deduct_in": deduct,
            "stub_mark_in": stub - deduct,
        }

    def render_conduit(tid, d, u):
        return _conduit(tid, d, u)

    def _gaslog(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        has_json = "readings" in d
        has_csv = "readings_csv" in d
        if has_json == has_csv:
            return u.inv(tid, "bad_value")
        rows = []
        if has_csv:
            parsed = u.parse_csv(
                d.get("readings_csv"),
                ("entry_date", "o2_tenths_pct", "lel_pct", "h2s_ppm", "co_ppm", "attendant", "signed_off", "bump_date"),
                100,
            )
            if parsed is None or not parsed:
                return u.inv(tid, "bad_value")
            for r in parsed:
                ed = u.parse_date(r[0])
                o2 = u.csv_int(r[1], 0, 1000)
                lel = u.csv_int(r[2], 0, 100)
                h2s = u.csv_int(r[3], 0, 10000)
                co = u.csv_int(r[4], 0, 100000)
                att = u.str_id(r[5], 40)
                signed = u.csv_bool(r[6])
                bd = u.parse_date(r[7])
                if ed is None or o2 is None or lel is None or h2s is None or co is None or att is None or signed is None or bd is None:
                    return u.inv(tid, "bad_value")
                rows.append((ed, o2, lel, h2s, co, att, signed, bd))
        else:
            raw = d.get("readings")
            if type(raw) is not list or not raw or len(raw) > 100:
                return u.inv(tid, "bad_value")
            for r in raw:
                if type(r) is not list or len(r) != 8:
                    return u.inv(tid, "bad_value")
                ed = u.parse_date(r[0])
                o2 = u.int_in(r[1], 0, 1000)
                lel = u.int_in(r[2], 0, 100)
                h2s = u.int_in(r[3], 0, 10000)
                co = u.int_in(r[4], 0, 100000)
                att = u.str_id(r[5], 40)
                signed = r[6]
                bd = u.parse_date(r[7])
                if (
                    ed is None
                    or o2 is None
                    or lel is None
                    or h2s is None
                    or co is None
                    or att is None
                    or type(signed) is not bool
                    or bd is None
                ):
                    return u.inv(tid, "bad_value")
                rows.append((ed, o2, lel, h2s, co, att, signed, bd))
        violations = 0
        min_o2 = 1000
        max_lel = max_h2s = max_co = 0
        for ed, o2, lel, h2s, co, att, signed, bd in rows:
            ok = (
                195 <= o2 <= 235
                and lel < 10
                and h2s < 10
                and co < 35
                and signed is True
                and (ed - bd).days in (0, 1)
            )
            if not ok:
                violations += 1
            if o2 < min_o2:
                min_o2 = o2
            if lel > max_lel:
                max_lel = lel
            if h2s > max_h2s:
                max_h2s = h2s
            if co > max_co:
                max_co = co
        return {
            "task_id": tid,
            "status": "valid",
            "total_rows": len(rows),
            "violation_rows": violations,
            "permit_ok": violations == 0,
            "min_o2_tenths_pct": min_o2,
            "max_lel_pct": max_lel,
            "max_h2s_ppm": max_h2s,
            "max_co_ppm": max_co,
        }

    def render_gaslog(tid, d, u):
        return _gaslog(tid, d, u)

    def _cpm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        acts = d.get("activities")
        deps = d.get("deps")
        if type(acts) is not list or not acts or len(acts) > 60 or type(deps) is not list or len(deps) > 200:
            return u.inv(tid, "bad_value")
        order = []
        dur = {}
        for r in acts:
            if type(r) is not list or len(r) != 2:
                return u.inv(tid, "bad_value")
            aid = u.str_id(r[0], 20)
            dv = u.int_in(r[1], 1, 100000)
            if aid is None or dv is None or aid in dur:
                return u.inv(tid, "bad_value")
            dur[aid] = dv
            order.append(aid)
        incoming = {a: [] for a in order}
        outgoing = {a: [] for a in order}
        indeg = {a: 0 for a in order}
        for r in deps:
            if type(r) is not list or len(r) != 3:
                return u.inv(tid, "bad_value")
            p = u.str_id(r[0], 20)
            s = u.str_id(r[1], 20)
            typ = u.str_id(r[2], 4)
            if p is None or s is None or typ is None or p not in dur or s not in dur or typ not in ("FS", "SS", "FF"):
                return u.inv(tid, "bad_value")
            incoming[s].append((p, typ))
            outgoing[p].append((s, typ))
            indeg[s] += 1
        queue = [a for a in order if indeg[a] == 0]
        topo = []
        qi = 0
        while qi < len(queue):
            cur = queue[qi]
            qi += 1
            topo.append(cur)
            for nxt, _typ in outgoing[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    queue.append(nxt)
        if len(topo) != len(order):
            return u.inv(tid, "bad_value")
        es = {}
        ef = {}
        for a in topo:
            start = 0
            for p, typ in incoming[a]:
                if typ == "FS":
                    need = ef[p]
                elif typ == "SS":
                    need = es[p]
                else:
                    need = ef[p] - dur[a]
                if need > start:
                    start = need
            es[a] = start
            ef[a] = start + dur[a]
        proj = max(ef.values())
        lf = {a: proj for a in order}
        ls = {}
        for a in reversed(topo):
            end = lf[a]
            for s, typ in outgoing[a]:
                if typ == "FS":
                    bound = ls[s]
                elif typ == "SS":
                    bound = ls[s] + dur[a]
                else:
                    bound = lf[s]
                if bound < end:
                    end = bound
            lf[a] = end
            ls[a] = end - dur[a]
        sched = []
        critical = []
        for a in order:
            tf = ls[a] - es[a]
            if not outgoing[a]:
                ff = proj - ef[a]
            else:
                ff = None
                for s, typ in outgoing[a]:
                    if typ == "FS":
                        slack = es[s] - ef[a]
                    elif typ == "SS":
                        slack = es[s] - es[a]
                    else:
                        slack = ef[s] - ef[a]
                    if ff is None or slack < ff:
                        ff = slack
            sched.append([a, es[a], ef[a], ls[a], lf[a], tf, ff])
            if tf == 0:
                critical.append(a)
        return {
            "task_id": tid,
            "status": "valid",
            "project_duration_days": proj,
            "critical_path": critical,
            "schedule": sched,
        }

    def render_cpm(tid, d, u):
        return _cpm(tid, d, u)

    RENDER_FNS = {
        "mfg-concrete-maturity-degreedays": render_maturity,
        "mfg-concrete-sawcut-core-billing": render_sawcut,
        "mfg-conduit-bending-offset-math": render_conduit,
        "mfg-confined-space-gas-log-qa": render_gaslog,
        "mfg-cpm-forward-backward-float": render_cpm,
    }
    return RENDER_FNS


def _init_b2():
    def fn_crane(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("r", "it", "bl", "rg", "rc", "pct", "rad", "ma", "sb")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_value")
        r = u.str_id(d["r"], 80)
        it = u.int_in(d["it"], 0, 500000)
        bl = u.int_in(d["bl"], 0, 100000)
        rg = u.int_in(d["rg"], 0, 100000)
        rc = u.int_in(d["rc"], 1, 2000000)
        pct = u.int_in(d["pct"], 0, 100)
        rad = u.int_in(d["rad"], 1, 500)
        ma = u.int_in(d["ma"], 1, 10000)
        sb = u.int_in(d["sb"], 1, 100000)
        if None in (r, it, bl, rg, rc, pct, rad, ma, sb):
            return u.inv(tid, "bad_value")
        if pct not in (75, 85):
            return u.inv(tid, "bad_value")
        gross = it + bl + rg
        allowed = u.div_he(rc * pct, 100)
        bearing = u.div_he(gross, ma)
        cap_ok = gross <= allowed
        soil_ok = bearing <= sb
        return {"task_id": tid, "status": "valid", "gross_lb": gross, "allowed_lb": allowed,
                "capacity_ok": cap_ok, "bearing_psf": bearing, "soil_ok": soil_ok,
                "pass": cap_ok and soil_ok}

    def fn_csi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("r", "bid", "c1", "v1", "c2", "v2", "c3", "v3")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_value")
        r = u.str_id(d["r"], 80)
        bid = u.int_in(d["bid"], 0, 1000000000)
        v1 = u.int_in(d["v1"], 0, 1000000000)
        v2 = u.int_in(d["v2"], 0, 1000000000)
        v3 = u.int_in(d["v3"], 0, 1000000000)
        if None in (r, bid, v1, v2, v3):
            return u.inv(tid, "bad_value")
        c1, c2, c3 = d["c1"], d["c2"], d["c3"]
        for c in (c1, c2, c3):
            if not isinstance(c, str) or len(c) != 6:
                return u.inv(tid, "bad_value")
            if not all("0" <= ch <= "9" for ch in c):
                return u.inv(tid, "bad_value")
            dv = int(c[:2])
            if dv < 1 or dv > 48:
                return u.inv(tid, "bad_value")
        divs = {}
        for c, v in ((c1, v1), (c2, v2), (c3, v3)):
            k = c[:2]
            divs[k] = divs.get(k, 0) + v
        total = v1 + v2 + v3
        return {"task_id": tid, "status": "valid", "divisions": len(divs),
                "line_total_cents": total, "tie_out": total == bid, "orphan_count": 0}

    def fn_curb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("r", "cl", "cw", "ch", "wl", "ww", "rc")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_value")
        r = u.str_id(d["r"], 80)
        cl = u.int_in(d["cl"], 0, 50000)
        cw = u.int_in(d["cw"], 1, 48)
        ch = u.int_in(d["ch"], 1, 48)
        wl = u.int_in(d["wl"], 0, 50000)
        ww = u.int_in(d["ww"], 0, 24)
        rc = u.int_in(d["rc"], 0, 200)
        if None in (r, cl, cw, ch, wl, ww, rc):
            return u.inv(tid, "bad_value")
        if ww not in (4, 6):
            return u.inv(tid, "bad_value")
        curb_cy = u.div_he(cl * 12 * cw * ch, 46656)
        walk_cy = u.div_he(wl * 12 * ww * 12 * 4, 46656)
        tot_lf = cl + wl
        joints = (tot_lf + 19) // 20 if tot_lf > 0 else 0
        exp_lf = joints * ww
        saws = (wl + 9) // 10 if wl > 0 else 0
        saw_lf = saws * ww
        mats = (rc * 5 + 3) // 4 if rc > 0 else 0
        return {"task_id": tid, "status": "valid", "curb_cy": curb_cy, "walk_cy": walk_cy,
                "total_cy": curb_cy + walk_cy, "joint_count": joints,
                "expansion_joint_lf": exp_lf, "sawcut_lf": saw_lf, "ada_mats": mats}

    def fn_cw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("r", "b", "l", "bw", "lh", "w1", "h1", "q1", "t1", "w2", "h2", "q2", "t2")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_value")
        r = u.str_id(d["r"], 80)
        b = u.int_in(d["b"], 1, 50)
        l = u.int_in(d["l"], 1, 50)
        bw = u.int_in(d["bw"], 12, 240)
        lh = u.int_in(d["lh"], 12, 240)
        w1 = u.int_in(d["w1"], 4, 240)
        h1 = u.int_in(d["h1"], 4, 240)
        q1 = u.int_in(d["q1"], 0, 500)
        w2 = u.int_in(d["w2"], 4, 240)
        h2 = u.int_in(d["h2"], 4, 240)
        q2 = u.int_in(d["q2"], 0, 500)
        if None in (r, b, l, bw, lh, w1, h1, q1, w2, h2, q2):
            return u.inv(tid, "bad_value")
        tb = []
        for t in (d["t1"], d["t2"]):
            if isinstance(t, bool):
                tb.append(t)
            elif isinstance(t, str) and t in ("true", "false"):
                tb.append(t == "true")
            else:
                return u.inv(tid, "bad_value")
        t1, t2 = tb[0], tb[1]
        glass = u.div_he(q1 * w1 * h1 + q2 * w2 * h2, 144)
        vlf = u.div_he((b + 1) * l * lh, 12)
        hlf = u.div_he(b * (l + 1) * bw, 12)
        gasket = u.div_he(2 * (q1 * (w1 + h1) + q2 * (w2 + h2)), 12)
        uniq = {}
        for w, h, t, q in ((w1, h1, t1, q1), (w2, h2, t2, q2)):
            if q > 0:
                uniq[(w, h, t)] = uniq.get((w, h, t), 0) + q
        tempered = (q1 if t1 else 0) + (q2 if t2 else 0)
        return {"task_id": tid, "status": "valid", "glass_sqft": glass,
                "unique_igu": len(uniq), "tempered_qty": tempered,
                "vertical_mullion_lf": vlf, "horizontal_mullion_lf": hlf,
                "total_mullion_lf": vlf + hlf, "gasket_lf": gasket}

    def fn_cx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("r", "ts", "es", "fs", "fl", "tr", "ta")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_value")
        r = u.str_id(d["r"], 80)
        ts = u.int_in(d["ts"], 1, 10000)
        es = u.int_in(d["es"], 0, 10000)
        fs = u.int_in(d["fs"], 0, 10000)
        fl = u.int_in(d["fl"], 0, 10000)
        tr = u.int_in(d["tr"], 0, 10000)
        ta = u.int_in(d["ta"], 0, 10000)
        if None in (r, ts, es, fs, fl, tr, ta):
            return u.inv(tid, "bad_value")
        if es > ts or fs > es or fl > fs:
            return u.inv(tid, "bad_value")
        ex_ok = es == ts
        tr_ok = ta >= tr
        is_ok = fl == fs
        return {"task_id": tid, "status": "valid", "execution_ok": ex_ok,
                "trends_ok": tr_ok, "issues_ok": is_ok, "all_ok": ex_ok and tr_ok and is_ok,
                "open_steps": ts - es, "missing_trends": max(0, tr - ta),
                "unlinked_issues": fs - fl}

    RENDER_FNS = {
        "mfg-crane-lift-chart-rigging-qa": fn_crane,
        "mfg-csi-masterformat-cost-rollup": fn_csi,
        "mfg-curb-sidewalk-ada-mat-qty": fn_curb,
        "mfg-curtainwall-mullion-glazing": fn_cw,
        "mfg-cx-fpt-commissioning-log-qa": fn_cx,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_anchor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("hole_dia_mm", "anchor_dia_mm", "embed_mm", "holes", "temp_f", "cartridge_ml")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        bounds = (
            ("hole_dia_mm", 2, 200), ("anchor_dia_mm", 1, 199), ("embed_mm", 10, 5000),
            ("holes", 1, 10000), ("temp_f", -20, 150), ("cartridge_ml", 50, 5000),
        )
        v = {}
        for k, lo, hi in bounds:
            x = d.get(k)
            if isinstance(x, bool) or not isinstance(x, int):
                return u.inv(tid, "field")
            z = u.int_in(x, lo, hi)
            if z is None:
                return u.inv(tid, "range")
            v[k] = z
        D = v["hole_dia_mm"]
        a = v["anchor_dia_mm"]
        if a >= D:
            return u.inv(tid, "geometry")
        num = 355 * (D * D - a * a) * v["embed_mm"] * v["holes"] * 115
        den_ml = 113 * 4 * 1000 * 100
        total_ml = u.div_he(num, den_ml)
        den = den_ml * v["cartridge_ml"]
        carts = (num + den - 1) // den
        t = v["temp_f"]
        if t < 40:
            gel, cure = 60, 1440
        elif t < 60:
            gel, cure = 30, 720
        elif t < 80:
            gel, cure = 15, 360
        elif t <= 100:
            gel, cure = 10, 240
        else:
            gel, cure = 8, 180
        return {
            "task_id": tid, "status": "valid", "total_ml": total_ml,
            "cartridges": carts, "waste_pct": 15, "gel_min": gel, "cure_min": cure,
        }

    def fn_render_floor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("area_sqft", "mvt_lbs", "rh_pct", "coats", "coverage_sqft_per_kit")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        bounds = (
            ("area_sqft", 1, 5000000), ("mvt_lbs", 0, 20), ("rh_pct", 0, 100),
            ("coats", 1, 10), ("coverage_sqft_per_kit", 1, 5000),
        )
        v = {}
        for k, lo, hi in bounds:
            x = d.get(k)
            if isinstance(x, bool) or not isinstance(x, int):
                return u.inv(tid, "field")
            z = u.int_in(x, lo, hi)
            if z is None:
                return u.inv(tid, "range")
            v[k] = z
        vapor = (v["mvt_lbs"] > 3) or (v["rh_pct"] > 80)
        per = (v["area_sqft"] + v["coverage_sqft_per_kit"] - 1) // v["coverage_sqft_per_kit"]
        return {
            "task_id": tid, "status": "valid", "vapor_barrier": vapor,
            "kits_per_coat": per, "total_kits": per * v["coats"],
            "standard_permitted": not vapor,
        }

    def fn_render_rental(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("days", "daily_cents", "weekly_cents", "monthly_cents",
               "off_rent_days", "credit_cents_per_day", "billed_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        bounds = (
            ("days", 1, 3650), ("daily_cents", 1, 100000000),
            ("weekly_cents", 1, 1000000000), ("monthly_cents", 1, 10000000000),
            ("off_rent_days", 0, 3650), ("credit_cents_per_day", 0, 100000000),
            ("billed_cents", 0, 1000000000000),
        )
        v = {}
        for k, lo, hi in bounds:
            x = d.get(k)
            if isinstance(x, bool) or not isinstance(x, int):
                return u.inv(tid, "field")
            z = u.int_in(x, lo, hi)
            if z is None:
                return u.inv(tid, "range")
            v[k] = z
        days = v["days"]
        if v["off_rent_days"] > days:
            return u.inv(tid, "relation")
        best = None
        for m in range((days + 29) // 30 + 1):
            rem = days - 30 * m
            if rem < 0:
                rem = 0
            for w in range((rem + 6) // 7 + 1):
                rem2 = rem - 7 * w
                if rem2 < 0:
                    rem2 = 0
                cost = m * v["monthly_cents"] + w * v["weekly_cents"] + rem2 * v["daily_cents"]
                if best is None or cost < best[0]:
                    best = (cost, m, w, rem2)
        cost, m, w, rem2 = best
        credit = v["off_rent_days"] * v["credit_cents_per_day"]
        net = cost - credit
        if net < 0:
            net = 0
        over = v["billed_cents"] > net
        over_c = v["billed_cents"] - net if over else 0
        return {
            "task_id": tid, "status": "valid", "billing_months": m,
            "billing_weeks": w, "billing_days": rem2, "optimal_cents": cost,
            "credit_cents": credit, "net_due_cents": net,
            "overbilled": over, "overbilled_cents": over_c,
        }

    def fn_render_evm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        js = d.get("rows") if "rows" in d else None
        cv = d.get("rows_csv") if "rows_csv" in d else None
        if js is None and cv is None:
            return u.need(tid, ["rows"])
        use_csv = js is None
        if use_csv:
            if not isinstance(cv, str):
                return u.inv(tid, "csv")
            rows = u.parse_csv(
                cv, ("wbs", "bac_cents", "pv_cents", "ev_cents", "ac_cents", "active"),
                max_rows=50,
            )
            if rows is None:
                return u.inv(tid, "csv")
        else:
            if not isinstance(js, list):
                return u.inv(tid, "rows")
            rows = js
        if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "rows")
        tb = tp = te = ta = 0
        eacs = []
        count = 0
        for r in rows:
            if not isinstance(r, (list, tuple)) or len(r) != 6:
                return u.inv(tid, "row")
            if not isinstance(r[0], str) or u.str_id(r[0], cap=40) is None:
                return u.inv(tid, "row")
            nums = []
            for cell in r[1:5]:
                if isinstance(cell, bool):
                    return u.inv(tid, "row")
                if isinstance(cell, int):
                    z = u.int_in(cell, 0, 1000000000000)
                elif isinstance(cell, str):
                    z = u.csv_int(cell, 0, 1000000000000)
                else:
                    return u.inv(tid, "row")
                if z is None:
                    return u.inv(tid, "row")
                nums.append(z)
            acell = r[5]
            if isinstance(acell, bool):
                act = acell
            elif isinstance(acell, str):
                act = u.csv_bool(acell)
            else:
                return u.inv(tid, "row")
            if act is None:
                return u.inv(tid, "row")
            if not act:
                continue
            bac, pv, ev, ac = nums
            if ev > bac:
                return u.inv(tid, "ev_bac")
            tb += bac
            tp += pv
            te += ev
            ta += ac
            eacs.append(u.div_he(bac * ac, ev) if ev > 0 else ac + (bac - ev))
            count += 1
        if count == 0:
            return u.inv(tid, "empty")
        cpi = u.div_he(te * 10000, ta) if ta > 0 else 0
        spi = u.div_he(te * 10000, tp) if tp > 0 else 0
        eac_cpi = u.div_he(tb * ta, te) if te > 0 else ta + (tb - te)
        eac_atyp = ta + (tb - te)
        eac_comp = ta + u.div_he((tb - te) * ta * tp, te * te) if (te > 0 and tp > 0) else ta + (tb - te)
        tcpi = u.div_he((tb - te) * 10000, tb - ta) if (tb - ta) > 0 else 0
        return {
            "task_id": tid, "status": "valid", "active_rows": count,
            "bac_cents": tb, "pv_cents": tp, "ev_cents": te, "ac_cents": ta,
            "cv_cents": te - ta, "sv_cents": te - tp, "cpi_bp": cpi, "spi_bp": spi,
            "eac_cpi_cents": eac_cpi, "eac_atypical_cents": eac_atyp,
            "eac_composite_cents": eac_comp, "etc_cents": eac_cpi - ta,
            "tcpi_bp": tcpi, "wbs_eac_cents": eacs,
        }

    def fn_render_fault(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("transformer_kva", "z_pct_bp", "secondary_v", "wire_size", "length_ft", "aic_ka_x10")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        bounds = (
            ("transformer_kva", 5, 100000), ("z_pct_bp", 50, 2500),
            ("secondary_v", 120, 1000), ("aic_ka_x10", 10, 20000),
        )
        v = {}
        for k, lo, hi in bounds:
            x = d.get(k)
            if isinstance(x, bool) or not isinstance(x, int):
                return u.inv(tid, "field")
            z = u.int_in(x, lo, hi)
            if z is None:
                return u.inv(tid, "range")
            v[k] = z
        ws = d.get("wire_size")
        if not isinstance(ws, str):
            return u.inv(tid, "field")
        ws = u.str_id(ws, cap=10)
        if ws is None:
            return u.inv(tid, "field")
        fmap = {
            "14": 20000000, "12": 12000000, "10": 7500000, "8": 4800000,
            "6": 3000000, "4": 1900000, "3": 1500000, "2": 1200000,
            "1": 960000, "1/0": 760000, "2/0": 610000, "3/0": 480000,
            "4/0": 380000, "250": 310000, "300": 260000, "350": 220000,
            "400": 190000, "500": 160000,
        }
        if ws not in fmap:
            return u.inv(tid, "wire")
        lf = d.get("length_ft")
        if isinstance(lf, bool) or not isinstance(lf, int):
            return u.inv(tid, "field")
        lf = u.int_in(lf, 0, 20000)
        if lf is None:
            return u.inv(tid, "range")
        num_tr = v["transformer_kva"] * 1000 * 10000 * 100000
        den_tr = 173205 * v["secondary_v"] * v["z_pct_bp"]
        tr_ka = u.div_he(num_tr, den_tr * 10)
        num = num_tr * 1000000000
        den = den_tr * (1000000000 + fmap[ws] * lf)
        fault_ka = u.div_he(num, den * 10)
        aic_ka = v["aic_ka_x10"] * 10
        return {
            "task_id": tid, "status": "valid", "transformer_fault_ka_x100": tr_ka,
            "available_fault_ka_x100": fault_ka, "aic_ka_x100": aic_ka,
            "passes": aic_ka >= fault_ka,
        }

    RENDER_FNS = {
        "mfg-epoxy-anchor-embed-gel-calc": fn_render_anchor,
        "mfg-epoxy-floor-coating-mvt-qa": fn_render_floor,
        "mfg-equip-rental-week-month-opt": fn_render_rental,
        "mfg-evm-cpi-spi-eac-forecast": fn_render_evm,
        "mfg-fault-current-aic-point2pt": fn_render_fault,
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
