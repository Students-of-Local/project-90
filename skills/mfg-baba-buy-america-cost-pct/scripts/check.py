#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-baba-buy-america-cost-pct."""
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
    def fn_check_baba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        miss = []
        for k in ("steel_domestic_pct", "mfg_domestic_cents", "total_component_cents"):
            if k not in d or d.get(k) is None or d.get(k) == "":
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        steel = u.int_in(d.get("steel_domestic_pct"), 0, 100)
        mfg = u.int_in(d.get("mfg_domestic_cents"), 0, 1000000000000)
        total = u.int_in(d.get("total_component_cents"), 1, 1000000000000)
        if steel is None or mfg is None or total is None:
            return u.inv(tid, "bad_value")
        if steel != 100 or mfg > total or mfg * 100 < 55 * total:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "steel_ok": True, "mfg_ok": True, "mfg_share_bps": u.div_he(mfg * 10000, total)}

    def fn_check_bid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = []
        a = d.get("allow_cents")
        if "allow_cents" not in d or a is None or a == "":
            missing.append("allow_cents")
        vj = d.get("bids_json")
        vc = d.get("bids_csv")
        use_json = vj is not None and vj != ""
        use_csv = vc is not None and vc != ""
        if not use_json and not use_csv:
            missing.append("bids_json")
        if missing:
            return u.need(tid, missing)
        allow = u.int_in(a, 0, 1000000000)
        if allow is None:
            return u.inv(tid, "bad_value")
        rows = []
        if use_json:
            if not isinstance(vj, list) or len(vj) < 1 or len(vj) > 50:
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
            if table is None or len(table) < 1 or len(table) > 50:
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
            total = base + (allow if m else 0) + alt + bond
            scored.append((total, bidder))
        scored.sort()
        return {"task_id": tid, "status": "valid", "winner": scored[0][1], "winner_total_cents": scored[0][0], "ranked": [{"bidder": b, "reconciled_cents": t} for t, b in scored]}

    def fn_check_ach(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = []
        for k in ("cfm50", "conditioned_volume_cuft", "duct_cfm25", "conditioned_floor_area_sqft", "ach50_limit_x10", "duct_limit_x10"):
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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

    def fn_check_brick(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = []
        for k in ("net_wall_area_sqft", "wall_length_lf", "brick_type"):
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        area = u.int_in(d.get("net_wall_area_sqft"), 1, 10000000)
        lf = u.int_in(d.get("wall_length_lf"), 1, 10000000)
        bt = u.str_id(d.get("brick_type"))
        if area is None or lf is None or bt is None or bt not in ("modular", "queen", "king"):
            return u.inv(tid, "bad_value")
        if bt == "modular":
            ratio = 686
        elif bt == "queen":
            ratio = 576
        else:
            ratio = 461
        base = (area * ratio + 99) // 100
        bricks = (base * 105 + 99) // 100
        ties = (area * 144 + 255) // 256
        weeps = (lf * 12 + 23) // 24
        return {"task_id": tid, "status": "valid", "bricks": bricks, "ties": ties, "flashing_lf": lf, "weeps": weeps}

    def fn_check_cab(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = []
        for k in ("wall_length_in", "cabinet_widths_sum_in", "fillers_in", "appliance_clearances_in", "counter_length_in", "counter_depth_in", "cabinet_count"):
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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

    CHECK_FNS = {
        "mfg-baba-buy-america-cost-pct": fn_check_baba,
        "mfg-bid-leveling-scope-normalize": fn_check_bid,
        "mfg-blower-door-ach50-duct-cfm": fn_check_ach,
        "mfg-brick-veneer-ties-weeps-qty": fn_check_brick,
        "mfg-cabinet-countertop-bom-check": fn_check_cab,
    }
    return CHECK_FNS


def _init_b1():
    def check_maturity(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        datum = u.int_in(d.get("t0_f"), -100, 200)
        req_gate = u.int_in(d.get("gate_deg_hrs"), 1, 1000000)
        has_json, has_csv = ("readings" in d), ("readings_csv" in d)
        if datum is None or req_gate is None or has_json == has_csv:
            return u.inv(tid, "bad_value")
        samples = []
        if has_csv:
            tbl = u.parse_csv(d.get("readings_csv"), ("hour", "temp_f"), 200)
            if not tbl:
                return u.inv(tid, "bad_value")
            for idx, rec in enumerate(tbl, start=1):
                hr, tf = u.csv_int(rec[0], 1, 100000), u.csv_int(rec[1], -100, 300)
                if hr != idx or tf is None:
                    return u.inv(tid, "bad_value")
                samples.append(tf)
        else:
            raw = d.get("readings")
            if type(raw) is not list or not (1 <= len(raw) <= 200):
                return u.inv(tid, "bad_value")
            for idx, rec in enumerate(raw, start=1):
                if type(rec) is not list or len(rec) != 2:
                    return u.inv(tid, "bad_value")
                hr, tf = u.int_in(rec[0], 1, 100000), u.int_in(rec[1], -100, 300)
                if hr != idx or tf is None:
                    return u.inv(tid, "bad_value")
                samples.append(tf)
        deg_hrs = sum(max(0, tf - datum) for tf in samples)
        return {
            "task_id": tid,
            "status": "valid",
            "maturity_deg_hrs": deg_hrs,
            "gate_deg_hrs": req_gate,
            "gate_passed": deg_hrs >= req_gate,
            "sample_count": len(samples),
            "min_temp_f": min(samples),
            "max_temp_f": max(samples),
        }

    def check_sawcut(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        cuts, cores = d.get("cuts"), d.get("cores")
        r_saw = u.int_in(d.get("saw_rate_cents"), 0, 10**9)
        r_core = u.int_in(d.get("core_rate_cents"), 0, 10**9)
        min_trip = u.int_in(d.get("trip_min_cents"), 0, 10**12)
        if type(cuts) is not list or not (1 <= len(cuts) <= 100) or type(cores) is not list or len(cores) > 100:
            return u.inv(tid, "bad_value")
        if None in (r_saw, r_core, min_trip):
            return u.inv(tid, "bad_value")
        cut_pairs = []
        for rec in cuts:
            if type(rec) is not list or len(rec) != 2:
                return u.inv(tid, "bad_value")
            lf, dp = u.int_in(rec[0], 1, 100000), u.int_in(rec[1], 1, 1000)
            if lf is None or dp is None:
                return u.inv(tid, "bad_value")
            cut_pairs.append((lf, dp))
        core_pairs = []
        for rec in cores:
            if type(rec) is not list or len(rec) != 2:
                return u.inv(tid, "bad_value")
            dia, dp = u.int_in(rec[0], 1, 1000), u.int_in(rec[1], 1, 1000)
            if dia is None or dp is None:
                return u.inv(tid, "bad_value")
            core_pairs.append((dia, dp))
        tot_if = sum(lf * dp for lf, dp in cut_pairs)
        tot_cd = sum(dia * dp for dia, dp in core_pairs)
        saw_c = tot_if * r_saw
        core_c = tot_cd * r_core
        sub_c = saw_c + core_c
        use_min = sub_c < min_trip
        return {
            "task_id": tid,
            "status": "valid",
            "inch_feet": tot_if,
            "core_inch_dia": tot_cd,
            "saw_cents": saw_c,
            "core_cents": core_c,
            "subtotal_cents": sub_c,
            "trip_min_applied": use_min,
            "billed_cents": max(sub_c, min_trip),
        }

    def check_conduit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        off_in = u.int_in(d.get("offset_height_in"), 1, 10000)
        deg = u.int_in(d.get("angle_deg"), 0, 360)
        sz = u.str_id(d.get("conduit_size"), 10)
        stub_in = u.int_in(d.get("stub_height_in"), 1, 10000)
        bends = {30: (2, 1, 1, 4), 45: (1414, 1000, 3, 8), 60: (1155, 1000, 1, 2)}
        deducts = {"1/2": 5, "3/4": 6, "1": 8, "1-1/4": 11, "1-1/2": 14, "2": 16}
        if None in (off_in, deg, sz, stub_in) or deg not in bends or sz not in deducts:
            return u.inv(tid, "bad_value")
        ded = deducts[sz]
        if stub_in <= ded:
            return u.inv(tid, "bad_value")
        m_num, m_den, s_num, s_den = bends[deg]
        return {
            "task_id": tid,
            "status": "valid",
            "angle_deg": deg,
            "conduit_size": sz,
            "offset_spacing_in": u.div_he(off_in * m_num, m_den),
            "shrink_in": u.div_he(off_in * s_num, s_den),
            "bender_deduct_in": ded,
            "stub_mark_in": stub_in - ded,
        }

    def check_gaslog(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        has_json, has_csv = ("readings" in d), ("readings_csv" in d)
        if has_json == has_csv:
            return u.inv(tid, "bad_value")
        entries = []
        if has_csv:
            tbl = u.parse_csv(
                d.get("readings_csv"),
                ("entry_date", "o2_tenths_pct", "lel_pct", "h2s_ppm", "co_ppm", "attendant", "signed_off", "bump_date"),
                100,
            )
            if not tbl:
                return u.inv(tid, "bad_value")
            for rec in tbl:
                vals = (
                    u.parse_date(rec[0]), u.csv_int(rec[1], 0, 1000), u.csv_int(rec[2], 0, 100),
                    u.csv_int(rec[3], 0, 10000), u.csv_int(rec[4], 0, 100000),
                    u.str_id(rec[5], 40), u.csv_bool(rec[6]), u.parse_date(rec[7]),
                )
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_value")
                entries.append(vals)
        else:
            raw = d.get("readings")
            if type(raw) is not list or not (1 <= len(raw) <= 100):
                return u.inv(tid, "bad_value")
            for rec in raw:
                if type(rec) is not list or len(rec) != 8:
                    return u.inv(tid, "bad_value")
                vals = (
                    u.parse_date(rec[0]), u.int_in(rec[1], 0, 1000), u.int_in(rec[2], 0, 100),
                    u.int_in(rec[3], 0, 10000), u.int_in(rec[4], 0, 100000),
                    u.str_id(rec[5], 40), rec[6] if type(rec[6]) is bool else None, u.parse_date(rec[7]),
                )
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_value")
                entries.append(vals)
        bad_ct = sum(
            1 for ed, o2, lel, h2s, co, _att, signed, bd in entries
            if not (195 <= o2 <= 235 and lel < 10 and h2s < 10 and co < 35 and signed and (ed - bd).days in (0, 1))
        )
        return {
            "task_id": tid,
            "status": "valid",
            "total_rows": len(entries),
            "violation_rows": bad_ct,
            "permit_ok": bad_ct == 0,
            "min_o2_tenths_pct": min(e[1] for e in entries),
            "max_lel_pct": max(e[2] for e in entries),
            "max_h2s_ppm": max(e[3] for e in entries),
            "max_co_ppm": max(e[4] for e in entries),
        }

    def check_cpm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        acts, deps = d.get("activities"), d.get("deps")
        if type(acts) is not list or not (1 <= len(acts) <= 60) or type(deps) is not list or len(deps) > 200:
            return u.inv(tid, "bad_value")
        names = []
        durs: dict[str, int] = {}
        for rec in acts:
            if type(rec) is not list or len(rec) != 2:
                return u.inv(tid, "bad_value")
            aid, dv = u.str_id(rec[0], 20), u.int_in(rec[1], 1, 100000)
            if aid is None or dv is None or aid in durs:
                return u.inv(tid, "bad_value")
            durs[aid] = dv
            names.append(aid)
        preds: dict[str, list[tuple[str, str]]] = {a: [] for a in names}
        succs: dict[str, list[tuple[str, str]]] = {a: [] for a in names}
        for rec in deps:
            if type(rec) is not list or len(rec) != 3:
                return u.inv(tid, "bad_value")
            p, s, kind = u.str_id(rec[0], 20), u.str_id(rec[1], 20), u.str_id(rec[2], 4)
            if p not in durs or s not in durs or kind not in ("FS", "SS", "FF"):
                return u.inv(tid, "bad_value")
            preds[s].append((p, kind))
            succs[p].append((s, kind))
        # Independent iterative DFS 3-color cycle check + reverse-postorder topological sort.
        color = {a: 0 for a in names}
        post = []
        for root in names:
            if color[root] != 0:
                continue
            stack = [(root, 0)]
            color[root] = 1
            while stack:
                node, idx = stack[-1]
                adj = succs[node]
                if idx < len(adj):
                    stack[-1] = (node, idx + 1)
                    nxt = adj[idx][0]
                    if color[nxt] == 1:
                        return u.inv(tid, "bad_value")
                    if color[nxt] == 0:
                        color[nxt] = 1
                        stack.append((nxt, 0))
                else:
                    color[node] = 2
                    post.append(node)
                    stack.pop()
        topo = list(reversed(post))
        early_s: dict[str, int] = {}
        early_f: dict[str, int] = {}
        for a in topo:
            es_val = max(
                [0] + [
                    early_f[p] if k == "FS" else (early_s[p] if k == "SS" else early_f[p] - durs[a])
                    for p, k in preds[a]
                ]
            )
            early_s[a] = es_val
            early_f[a] = es_val + durs[a]
        makespan = max(early_f.values())
        late_f: dict[str, int] = {}
        late_s: dict[str, int] = {}
        for a in reversed(topo):
            lf_val = min(
                [makespan] + [
                    late_s[s] if k == "FS" else (late_s[s] + durs[a] if k == "SS" else late_f[s])
                    for s, k in succs[a]
                ]
            )
            late_f[a] = lf_val
            late_s[a] = lf_val - durs[a]
        rows = []
        crit = []
        for a in names:
            tf = late_s[a] - early_s[a]
            if not succs[a]:
                ff = makespan - early_f[a]
            else:
                ff = min(
                    (early_s[s] - early_f[a]) if k == "FS"
                    else ((early_s[s] - early_s[a]) if k == "SS" else (early_f[s] - early_f[a]))
                    for s, k in succs[a]
                )
            rows.append([a, early_s[a], early_f[a], late_s[a], late_f[a], tf, ff])
            if tf == 0:
                crit.append(a)
        return {
            "task_id": tid,
            "status": "valid",
            "project_duration_days": makespan,
            "critical_path": crit,
            "schedule": rows,
        }

    CHECK_FNS = {
        "mfg-concrete-maturity-degreedays": check_maturity,
        "mfg-concrete-sawcut-core-billing": check_sawcut,
        "mfg-conduit-bending-offset-math": check_conduit,
        "mfg-confined-space-gas-log-qa": check_gaslog,
        "mfg-cpm-forward-backward-float": check_cpm,
    }
    return CHECK_FNS


def _init_b2():
    def ck_crane(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("r", "it", "bl", "rg", "rc", "pct", "rad", "ma", "sb")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        if not set(d).issubset(fields):
            return u.inv(tid, "bad_value")
        ref = u.str_id(d["r"], 80)
        bounds = (("it", 0, 500000), ("bl", 0, 100000), ("rg", 0, 100000), ("rc", 1, 2000000), ("pct", 0, 100), ("rad", 1, 500), ("ma", 1, 10000), ("sb", 1, 100000))
        nums = [u.int_in(d[k], lo, hi) for k, lo, hi in bounds]
        if ref is None or any(v is None for v in nums):
            return u.inv(tid, "bad_value")
        item_wt, blk_wt, rig_wt, rated_cap, pct_lim, _rad, mat_area, soil_lim = nums
        if pct_lim not in (75, 85):
            return u.inv(tid, "bad_value")
        gross_lb = item_wt + blk_wt + rig_wt
        allow_lb = u.div_he(rated_cap * pct_lim, 100)
        psf = u.div_he(gross_lb, mat_area)
        ok_cap, ok_soil = (gross_lb <= allow_lb), (psf <= soil_lim)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_lb": gross_lb,
            "allowed_lb": allow_lb,
            "capacity_ok": ok_cap,
            "bearing_psf": psf,
            "soil_ok": ok_soil,
            "pass": ok_cap and ok_soil,
        }

    def ck_csi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("r", "bid", "c1", "v1", "c2", "v2", "c3", "v3")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        if not set(d).issubset(fields):
            return u.inv(tid, "bad_value")
        ref = u.str_id(d["r"], 80)
        bid_c = u.int_in(d["bid"], 0, 10**9)
        vals = [u.int_in(d[k], 0, 10**9) for k in ("v1", "v2", "v3")]
        if ref is None or bid_c is None or any(v is None for v in vals):
            return u.inv(tid, "bad_value")
        codes = (d["c1"], d["c2"], d["c3"])
        div_set = set()
        for code in codes:
            if type(code) is not str or len(code) != 6 or not code.isascii() or not code.isdigit():
                return u.inv(tid, "bad_value")
            div_no = int(code[:2])
            if not (1 <= div_no <= 48):
                return u.inv(tid, "bad_value")
            div_set.add(code[:2])
        line_sum = sum(vals)
        return {
            "task_id": tid,
            "status": "valid",
            "divisions": len(div_set),
            "line_total_cents": line_sum,
            "tie_out": line_sum == bid_c,
            "orphan_count": 0,
        }

    def ck_curb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("r", "cl", "cw", "ch", "wl", "ww", "rc")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        if not set(d).issubset(fields):
            return u.inv(tid, "bad_value")
        ref = u.str_id(d["r"], 80)
        cl = u.int_in(d["cl"], 0, 50000)
        cw = u.int_in(d["cw"], 1, 48)
        ch = u.int_in(d["ch"], 1, 48)
        wl = u.int_in(d["wl"], 0, 50000)
        ww = u.int_in(d["ww"], 0, 24)
        rc = u.int_in(d["rc"], 0, 200)
        if None in (ref, cl, cw, ch, wl, ww, rc) or ww not in (4, 6):
            return u.inv(tid, "bad_value")
        cu_in_per_cy = 36 * 36 * 36
        curb_cy = u.div_he(cl * 12 * cw * ch, cu_in_per_cy)
        walk_cy = u.div_he(wl * 144 * 4 * ww, cu_in_per_cy)
        total_lf = cl + wl
        n_joints = -(-total_lf // 20) if total_lf > 0 else 0
        n_saws = -(-wl // 10) if wl > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "curb_cy": curb_cy,
            "walk_cy": walk_cy,
            "total_cy": curb_cy + walk_cy,
            "joint_count": n_joints,
            "expansion_joint_lf": n_joints * ww,
            "sawcut_lf": n_saws * ww,
            "ada_mats": -(-(rc * 5) // 4) if rc > 0 else 0,
        }

    def ck_cw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("r", "b", "l", "bw", "lh", "w1", "h1", "q1", "t1", "w2", "h2", "q2", "t2")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        if not set(d).issubset(fields):
            return u.inv(tid, "bad_value")
        ref = u.str_id(d["r"], 80)
        bounds = (
            ("b", 1, 50), ("l", 1, 50), ("bw", 12, 240), ("lh", 12, 240),
            ("w1", 4, 240), ("h1", 4, 240), ("q1", 0, 500),
            ("w2", 4, 240), ("h2", 4, 240), ("q2", 0, 500),
        )
        nums = [u.int_in(d[k], lo, hi) for k, lo, hi in bounds]
        if ref is None or any(v is None for v in nums):
            return u.inv(tid, "bad_value")
        bays, lvls, bay_w, lvl_h, w1, h1, q1, w2, h2, q2 = nums
        flags = []
        for raw_t in (d["t1"], d["t2"]):
            if type(raw_t) is bool:
                flags.append(raw_t)
            elif raw_t in ("true", "false"):
                flags.append(raw_t == "true")
            else:
                return u.inv(tid, "bad_value")
        t1, t2 = flags
        panels = ((w1, h1, t1, q1), (w2, h2, t2, q2))
        sqin = sum(q * w * h for w, h, _, q in panels)
        v_lf = u.div_he((bays + 1) * lvls * lvl_h, 12)
        h_lf = u.div_he(bays * (lvls + 1) * bay_w, 12)
        gask = u.div_he(sum(q * (w + h) for w, h, _, q in panels), 6)
        distinct_igu = {(w, h, t) for w, h, t, q in panels if q > 0}
        return {
            "task_id": tid,
            "status": "valid",
            "glass_sqft": u.div_he(sqin, 144),
            "unique_igu": len(distinct_igu),
            "tempered_qty": sum(q for _, _, t, q in panels if t),
            "vertical_mullion_lf": v_lf,
            "horizontal_mullion_lf": h_lf,
            "total_mullion_lf": v_lf + h_lf,
            "gasket_lf": gask,
        }

    def ck_cx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("r", "ts", "es", "fs", "fl", "tr", "ta")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        if not set(d).issubset(fields):
            return u.inv(tid, "bad_value")
        ref = u.str_id(d["r"], 80)
        ts = u.int_in(d["ts"], 1, 10000)
        es = u.int_in(d["es"], 0, 10000)
        fs = u.int_in(d["fs"], 0, 10000)
        fl = u.int_in(d["fl"], 0, 10000)
        tr = u.int_in(d["tr"], 0, 10000)
        ta = u.int_in(d["ta"], 0, 10000)
        if None in (ref, ts, es, fs, fl, tr, ta) or es > ts or fs > es or fl > fs:
            return u.inv(tid, "bad_value")
        ok_exec, ok_trend, ok_iss = (es == ts), (ta >= tr), (fl == fs)
        return {
            "task_id": tid,
            "status": "valid",
            "execution_ok": ok_exec,
            "trends_ok": ok_trend,
            "issues_ok": ok_iss,
            "all_ok": ok_exec and ok_trend and ok_iss,
            "open_steps": ts - es,
            "missing_trends": max(0, tr - ta),
            "unlinked_issues": fs - fl,
        }

    CHECK_FNS = {
        "mfg-crane-lift-chart-rigging-qa": ck_crane,
        "mfg-csi-masterformat-cost-rollup": ck_csi,
        "mfg-curb-sidewalk-ada-mat-qty": ck_curb,
        "mfg-curtainwall-mullion-glazing": ck_cw,
        "mfg-cx-fpt-commissioning-log-qa": ck_cx,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_anchor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("hole_dia_mm", "anchor_dia_mm", "embed_mm", "holes", "temp_f", "cartridge_ml")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        lim = {
            "hole_dia_mm": (2, 200), "anchor_dia_mm": (1, 199), "embed_mm": (10, 5000),
            "holes": (1, 10000), "temp_f": (-20, 150), "cartridge_ml": (50, 5000),
        }
        vals = {}
        for k, (lo, hi) in lim.items():
            x = d.get(k)
            if type(x) is not int:
                return u.inv(tid, "field")
            z = u.int_in(x, lo, hi)
            if z is None:
                return u.inv(tid, "range")
            vals[k] = z
        hd = vals["hole_dia_mm"]
        ad = vals["anchor_dia_mm"]
        if ad >= hd:
            return u.inv(tid, "geometry")
        top = 355 * (hd * hd - ad * ad) * vals["embed_mm"] * vals["holes"] * 115
        bot = 113 * 4 * 1000 * 100
        ml = u.div_he(top, bot)
        unit = bot * vals["cartridge_ml"]
        carts = -((-top) // unit)
        temp = vals["temp_f"]
        if temp > 100:
            gel, cure = 8, 180
        elif temp >= 80:
            gel, cure = 10, 240
        elif temp >= 60:
            gel, cure = 15, 360
        elif temp >= 40:
            gel, cure = 30, 720
        else:
            gel, cure = 60, 1440
        return {
            "task_id": tid, "status": "valid", "total_ml": ml,
            "cartridges": carts, "waste_pct": 15, "gel_min": gel, "cure_min": cure,
        }

    def fn_check_floor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("area_sqft", "mvt_lbs", "rh_pct", "coats", "coverage_sqft_per_kit")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        lim = {
            "area_sqft": (1, 5000000), "mvt_lbs": (0, 20), "rh_pct": (0, 100),
            "coats": (1, 10), "coverage_sqft_per_kit": (1, 5000),
        }
        vals = {}
        for k, (lo, hi) in lim.items():
            x = d.get(k)
            if type(x) is not int:
                return u.inv(tid, "field")
            z = u.int_in(x, lo, hi)
            if z is None:
                return u.inv(tid, "range")
            vals[k] = z
        vb = vals["mvt_lbs"] > 3 or vals["rh_pct"] > 80
        kpc = -((-vals["area_sqft"]) // vals["coverage_sqft_per_kit"])
        return {
            "task_id": tid, "status": "valid", "vapor_barrier": vb,
            "kits_per_coat": kpc, "total_kits": kpc * vals["coats"],
            "standard_permitted": not vb,
        }

    def fn_check_rental(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("days", "daily_cents", "weekly_cents", "monthly_cents",
               "off_rent_days", "credit_cents_per_day", "billed_cents")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        lim = {
            "days": (1, 3650), "daily_cents": (1, 100000000),
            "weekly_cents": (1, 1000000000), "monthly_cents": (1, 10000000000),
            "off_rent_days": (0, 3650), "credit_cents_per_day": (0, 100000000),
            "billed_cents": (0, 1000000000000),
        }
        vals = {}
        for k, (lo, hi) in lim.items():
            x = d.get(k)
            if type(x) is not int:
                return u.inv(tid, "field")
            z = u.int_in(x, lo, hi)
            if z is None:
                return u.inv(tid, "range")
            vals[k] = z
        days = vals["days"]
        if vals["off_rent_days"] > days:
            return u.inv(tid, "relation")
        best = None
        max_m = (days + 29) // 30
        for mm in range(0, max_m + 1):
            left = days - 30 * mm
            if left < 0:
                left = 0
            max_w = (left + 6) // 7
            for ww in range(0, max_w + 1):
                dd = left - 7 * ww
                if dd < 0:
                    dd = 0
                c = mm * vals["monthly_cents"] + ww * vals["weekly_cents"] + dd * vals["daily_cents"]
                if best is None or c < best[0]:
                    best = [c, mm, ww, dd]
        opt, mm, ww, dd = best
        credit = vals["off_rent_days"] * vals["credit_cents_per_day"]
        net = max(0, opt - credit)
        over = vals["billed_cents"] > net
        return {
            "task_id": tid, "status": "valid", "billing_months": mm,
            "billing_weeks": ww, "billing_days": dd, "optimal_cents": opt,
            "credit_cents": credit, "net_due_cents": net,
            "overbilled": over, "overbilled_cents": vals["billed_cents"] - net if over else 0,
        }

    def fn_check_evm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        has_j = "rows" in d and d.get("rows") is not None
        has_c = "rows_csv" in d and d.get("rows_csv") is not None
        if not has_j and not has_c:
            return u.need(tid, ["rows"])
        if has_j:
            if not isinstance(d.get("rows"), list):
                return u.inv(tid, "rows")
            rows = d.get("rows")
        else:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "csv")
            rows = u.parse_csv(
                raw, ("wbs", "bac_cents", "pv_cents", "ev_cents", "ac_cents", "active"),
                max_rows=50,
            )
            if rows is None:
                return u.inv(tid, "csv")
        if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
            return u.inv(tid, "rows")
        tb = tp = te = ta = 0
        eacs = []
        n = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 6:
                return u.inv(tid, "row")
            if not isinstance(row[0], str) or u.str_id(row[0], cap=40) is None:
                return u.inv(tid, "row")
            vals = []
            for c in row[1:5]:
                if isinstance(c, bool):
                    return u.inv(tid, "row")
                if isinstance(c, int):
                    q = u.int_in(c, 0, 1000000000000)
                elif isinstance(c, str):
                    q = u.csv_int(c, 0, 1000000000000)
                else:
                    return u.inv(tid, "row")
                if q is None:
                    return u.inv(tid, "row")
                vals.append(q)
            a = row[5]
            if isinstance(a, bool):
                on = a
            elif isinstance(a, str):
                on = u.csv_bool(a)
            else:
                return u.inv(tid, "row")
            if on is None:
                return u.inv(tid, "row")
            if on is False:
                continue
            bac, pv, ev, ac = vals
            if ev > bac:
                return u.inv(tid, "ev_bac")
            tb += bac
            tp += pv
            te += ev
            ta += ac
            eacs.append(u.div_he(bac * ac, ev) if ev > 0 else ac + (bac - ev))
            n += 1
        if n == 0:
            return u.inv(tid, "empty")
        cpi = u.div_he(te * 10000, ta) if ta > 0 else 0
        spi = u.div_he(te * 10000, tp) if tp > 0 else 0
        eac_cpi = u.div_he(tb * ta, te) if te > 0 else (ta + tb - te)
        eac_atyp = ta + (tb - te)
        eac_comp = ta + u.div_he((tb - te) * ta * tp, te * te) if (te > 0 and tp > 0) else ta + (tb - te)
        tcpi = u.div_he((tb - te) * 10000, tb - ta) if (tb - ta) > 0 else 0
        return {
            "task_id": tid, "status": "valid", "active_rows": n,
            "bac_cents": tb, "pv_cents": tp, "ev_cents": te, "ac_cents": ta,
            "cv_cents": te - ta, "sv_cents": te - tp, "cpi_bp": cpi, "spi_bp": spi,
            "eac_cpi_cents": eac_cpi, "eac_atypical_cents": eac_atyp,
            "eac_composite_cents": eac_comp, "etc_cents": eac_cpi - ta,
            "tcpi_bp": tcpi, "wbs_eac_cents": eacs,
        }

    def fn_check_fault(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("transformer_kva", "z_pct_bp", "secondary_v", "wire_size", "length_ft", "aic_ka_x10")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        lim = {
            "transformer_kva": (5, 100000), "z_pct_bp": (50, 2500),
            "secondary_v": (120, 1000), "aic_ka_x10": (10, 20000),
        }
        vals = {}
        for k, (lo, hi) in lim.items():
            x = d.get(k)
            if type(x) is not int:
                return u.inv(tid, "field")
            z = u.int_in(x, lo, hi)
            if z is None:
                return u.inv(tid, "range")
            vals[k] = z
        wire = d.get("wire_size")
        if not isinstance(wire, str):
            return u.inv(tid, "field")
        wire = u.str_id(wire, cap=10)
        if wire is None:
            return u.inv(tid, "field")
        factors = {
            "14": 20000000, "12": 12000000, "10": 7500000, "8": 4800000,
            "6": 3000000, "4": 1900000, "3": 1500000, "2": 1200000,
            "1": 960000, "1/0": 760000, "2/0": 610000, "3/0": 480000,
            "4/0": 380000, "250": 310000, "300": 260000, "350": 220000,
            "400": 190000, "500": 160000,
        }
        if wire not in factors:
            return u.inv(tid, "wire")
        length = d.get("length_ft")
        if isinstance(length, bool) or not isinstance(length, int):
            return u.inv(tid, "field")
        length = u.int_in(length, 0, 20000)
        if length is None:
            return u.inv(tid, "range")
        ntr = vals["transformer_kva"] * 1000 * 10000 * 100000
        dtr = 173205 * vals["secondary_v"] * vals["z_pct_bp"]
        tr_x100 = u.div_he(ntr, dtr * 10)
        n = ntr * 1000000000
        dd = dtr * (1000000000 + factors[wire] * length)
        fault_x100 = u.div_he(n, dd * 10)
        aic_x100 = vals["aic_ka_x10"] * 10
        return {
            "task_id": tid, "status": "valid", "transformer_fault_ka_x100": tr_x100,
            "available_fault_ka_x100": fault_x100, "aic_ka_x100": aic_x100,
            "passes": aic_x100 >= fault_x100,
        }

    CHECK_FNS = {
        "mfg-epoxy-anchor-embed-gel-calc": fn_check_anchor,
        "mfg-epoxy-floor-coating-mvt-qa": fn_check_floor,
        "mfg-equip-rental-week-month-opt": fn_check_rental,
        "mfg-evm-cpi-spi-eac-forecast": fn_check_evm,
        "mfg-fault-current-aic-point2pt": fn_check_fault,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Infrastructure BOM + country-of-melt/mfg certs to BABA >55% domestic audit": "mfg-baba-buy-america-cost-pct",
  "Multi-bidder subcontractor proposal CSVs to normalized apples-to-apples matrix": "mfg-bid-leveling-scope-normalize",
  "Home/unit blower-door & duct-blaster test logs to IECC ACH50 & CFM25/100sqft": "mfg-blower-door-ach50-duct-cfm",
  "Brick elevation net areas + coursing bond to brick count, ties & mortar bags": "mfg-brick-veneer-ties-weeps-qty",
  "Kitchen/bath cabinet layout LF & elevations to box, countertop sqft & pulls": "mfg-cabinet-countertop-bom-check",
  "Embedded slab thermocouple hourly CSV to Nurse-Saul maturity & strip gate": "mfg-concrete-maturity-degreedays",
  "Field concrete wall-saw, slab-saw & core-drill daily tickets to inch-ft billing": "mfg-concrete-sawcut-core-billing",
  "EMT/RMC obstacle height, stub-up & radius to offset, 3-pt saddle & gain marks": "mfg-conduit-bending-offset-math",
  "Manhole/vault confined-space entry permit CSV (O2/LEL/H2S/CO) to OSHA QA": "mfg-confined-space-gas-log-qa",
  "Activity durations & FS/SS/FF dependencies to CPM ES/EF/LS/LF & critical path": "mfg-cpm-forward-backward-float",
  "Crane load-chart table + pick weights, radius & mat area to lift-plan QA": "mfg-crane-lift-chart-rigging-qa",
  "Estimate line items to 50-division CSI MasterFormat cost-code rollup": "mfg-csi-masterformat-cost-rollup",
  "Site linear curb, sidewalk width & curb-ramps to CY, expansion joints & mats": "mfg-curb-sidewalk-ada-mat-qty",
  "Storefront/curtainwall elevation grids to IGU glass sqft & mullion LF BOM": "mfg-curtainwall-mullion-glazing",
  "MEP Commissioning Functional Performance Test scripts to pass/issue log tie": "mfg-cx-fpt-commissioning-log-qa",
  "Structural adhesive-anchor hole dia, depth & substrate temp to cartridges & cure": "mfg-epoxy-anchor-embed-gel-calc",
  "Warehouse slab sqft + ASTM F1869/F2170 moisture tests to epoxy primer & kits": "mfg-epoxy-floor-coating-mvt-qa",
  "Field equipment daily check-in/out logs vs rental tariff to day/week/mo audit": "mfg-equip-rental-week-month-opt",
  "Cost-loaded schedule PV/EV/AC CSV to CPI, SPI, EAC, ETC & TCPI dashboard": "mfg-evm-cpi-spi-eac-forecast",
  "Utility transformer kVA/%Z + feeder wire/length to point-to-point SCA & AIC": "mfg-fault-current-aic-point2pt"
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
