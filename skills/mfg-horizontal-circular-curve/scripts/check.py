#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-horizontal-circular-curve.

Uses independent stdlib numerical primitives (decimal.Decimal ROUND_HALF_EVEN,
fractions.Fraction, math.sin/cos/tan/radians/ceil/isqrt, heapq Dijkstra) and
enforces physical/mathematical domain invariants before accepting valid outputs.
"""
from __future__ import annotations
import re

import argparse
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction
import heapq
import json
import math
from pathlib import Path
from typing import Any


def _reject_dup_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for k, v in pairs:
        if k in res:
            raise ValueError(f"duplicate key: {k}")
        res[k] = v
    return res


def _reject_json_const(token: str) -> Any:
    raise ValueError(f"non-finite constant: {token}")


def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_reject_dup_keys, parse_constant=_reject_json_const)


def _eq(left: Any, right: Any) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_eq(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_eq(a, b) for a, b in zip(left, right))
    return left == right


def _q_he(num: int, den: int) -> int:
    """Exact rational half-even rounding via fractions.Fraction."""
    return int(round(Fraction(num, den)))


def _dec_he(val: float) -> int:
    """Half-even integer rounding via decimal.Decimal."""
    return int(Decimal(str(val)).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))


def _ascii_digits(text: str) -> bool:
    return bool(text) and all("0" <= ch <= "9" for ch in text)


def _bounded_int(val: Any, lo: int, hi: int) -> int | None:
    return val if (type(val) is int and lo <= val <= hi) else None


def _clean_str(val: Any, max_len: int = 80) -> str | None:
    if type(val) is not str or not val or len(val) > max_len or val != val.strip():
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in val):
        return None
    return val


def _csv_cell_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    if cell[0] == "-" and lo < 0 and len(cell) > 1:
        neg, digits = True, cell[1:]
    else:
        neg, digits = False, cell
    if not _ascii_digits(digits):
        return None
    trimmed = digits.lstrip("0") or "0"
    max_digits = max(len(str(abs(lo))), len(str(abs(hi))))
    if len(trimmed) > max_digits:
        return None
    num = -int(trimmed) if neg else int(trimmed)
    return num if lo <= num <= hi else None


def _csv_cell_bool(cell: str) -> bool | None:
    if cell == "true":
        return True
    if cell == "false":
        return False
    return None


def _parse_csv_table(raw: Any, header: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    """Strict RFC-4180 CSV parser rejecting bare CR, unquoted quotes, and oversize inputs."""
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    records: list[list[str]] = []
    cols: list[str] = []
    field: list[str] = []
    in_quotes = False
    after_quote = False
    at_start = True
    idx = 0
    length = len(raw)
    width = len(header)

    while idx < length:
        ch = raw[idx]
        if in_quotes:
            if ch == '"':
                if idx + 1 < length and raw[idx + 1] == '"':
                    field.append('"')
                    idx += 2
                else:
                    in_quotes = False
                    after_quote = True
                    idx += 1
            else:
                field.append(ch)
                idx += 1
            if len(field) > 4096:
                return None
            continue

        if after_quote:
            if ch == ",":
                cols.append("".join(field))
                field = []
                after_quote = False
                at_start = True
                idx += 1
            elif ch == "\n":
                cols.append("".join(field))
                field = []
                records.append(cols)
                cols = []
                after_quote = False
                at_start = True
                idx += 1
            elif ch == "\r" and idx + 1 < length and raw[idx + 1] == "\n":
                cols.append("".join(field))
                field = []
                records.append(cols)
                cols = []
                after_quote = False
                at_start = True
                idx += 2
            else:
                return None
        elif at_start and ch == '"':
            in_quotes = True
            at_start = False
            idx += 1
        elif ch == '"':
            return None
        elif ch == ",":
            cols.append("".join(field))
            field = []
            at_start = True
            idx += 1
        elif ch == "\n":
            if not cols and not field:
                return None
            cols.append("".join(field))
            field = []
            records.append(cols)
            cols = []
            at_start = True
            idx += 1
        elif ch == "\r" and idx + 1 < length and raw[idx + 1] == "\n":
            if not cols and not field:
                return None
            cols.append("".join(field))
            field = []
            records.append(cols)
            cols = []
            at_start = True
            idx += 2
        elif ch == "\r":
            return None
        else:
            field.append(ch)
            at_start = False
            idx += 1
            if len(field) > 4096:
                return None

        if len(records) > max_rows + 1:
            return None

    if in_quotes:
        return None
    if cols or field or after_quote:
        cols.append("".join(field))
        records.append(cols)
    if len(records) < 2 or len(records) > max_rows + 1:
        return None
    if tuple(records[0]) != header:
        return None
    body = records[1:]
    return body if all(len(r) == width for r in body) else None


REQ_FIELDS: dict[str, list[str]] = {
    "mfg-horizontal-circular-curve": ["delta_deg", "radius_ft", "speed_mph", "e_pct", "station_pi_ft"],
    "mfg-ibc-ch29-plumbing-fixtures": ["occupancy", "male_occ", "female_occ"],
    "mfg-ibc-ch5-allowable-height-area": [
        "construction", "occupancy", "frontage_pct", "street_width_ft",
        "sprinklered", "stories", "proposed_area_sqft",
    ],
    "mfg-ibc-egress-width-exit-sep": [
        "occupant_load", "sprinklered", "stair_width_cin", "door_width_cin",
        "exits", "diagonal_ft", "exit_sep_ft",
    ],
    "mfg-ibc-fire-barrier-opening-qa": ["wall_rating_hr", "door_rating_min", "damper_type", "damper_rating_min"],
    "mfg-ibc-travel-deadend-path-qa": ["rooms", "edges", "exits", "sprinklered", "dead_end_ft", "common_path_ft"],
    "mfg-iecc-ua-envelope-tradeoff": ["climate_zone", "assemblies", "baseline_ua_milli"],
    "mfg-ieee1547-volt-var-q-curve": [
        "s_kva", "p_kw", "v_milli", "f_milli", "v1_milli", "v2_milli",
        "v3_milli", "v4_milli", "qmax_kvar", "f_start_milli", "f_end_milli", "p_min_kw",
    ],
    "mfg-ieee519-harmonic-tdd-kfactor": ["i1_a", "isc_a", "il_a", "harmonics"],
    "mfg-ieee80-substation-step-touch": [
        "rho_ohmm", "rho_s_ohmm", "cs_x1000", "tf_ms", "grid_l_m", "grid_w_m",
        "nx", "ny", "n_rods", "rod_len_m", "if_a",
    ],
    "mfg-ro-membrane-recovery-osmotic": [
        "tds_mg_l", "perm_tds_mg_l", "temp_c", "area_sqft",
        "pressure_psi", "feed_gpd", "perm_gpd", "spec_gfd",
    ],
    "mfg-rusle-soil-loss-silt-fence": [
        "r_x100", "k_x100", "ls_x100", "c_x100", "p_x100", "acres", "fence_ft", "fence_limit_ft",
    ],
    "mfg-sabine-rt60-acoustic-calc": ["volume_cuft", "surface_sqft", "a500_x100", "a1000_x100", "a2000_x100"],
    "mfg-sanitary-sewer-harmon-peak": ["pipe_diameter_in", "slope_x1000"],
    "mfg-scrubber-packed-htl-flood": [
        "gas_acfm", "liquid_gpm", "fp", "henry_k_x100", "hog_x10", "nog_x10", "diam_x10",
    ],
    "mfg-tms402-masonry-wall-pm-qa": ["h_in", "t_in", "d_in", "P_lb", "Mu_lb_in", "As_mil", "fy_psi", "f_m_psi"],
    "mfg-transformer-dga-duval-rogers": ["h2_ppm", "ch4_ppm", "c2h2_ppm", "c2h4_ppm", "c2h6_ppm"],
    "mfg-uav-breguet-stall-wing-load": [
        "mtow_g", "wing_cm2", "clmax_milli", "ld_ratio", "thrust_n",
        "speed_mps", "battery_wh", "eta_permille", "sfc_g_per_kwh", "fuel_g",
    ],
    "mfg-ups-battery-peukert-runtime": [
        "load_kw", "pf_permille", "inv_eff_permille", "aging_permille",
        "temp_permille", "cells_series", "cell_wh", "sla_min",
    ],
    "mfg-uscs-aashto-soil-classify": ["soil_rows"],
}

CSV_MODES: dict[str, tuple[str, str]] = {
    "mfg-sanitary-sewer-harmon-peak": ("sewershed_rows", "sewershed_csv"),
    "mfg-uscs-aashto-soil-classify": ("soil_rows", "lab_csv"),
}

ALLOWED_FIELDS: dict[str, set[str]] = {
    tid: set(req) | (set(CSV_MODES[tid]) if tid in CSV_MODES else set())
    for tid, req in REQ_FIELDS.items()
}

KEY_TO_TASK: dict[str, str] = {tid: tid for tid in REQ_FIELDS}


class _VerifierCtx:
    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}


_H = _VerifierCtx()


def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    if not set(payload.keys()).issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if pair is not None:
        jf, cf = pair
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


def _verify_curve(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    delta = _bounded_int(d["delta_deg"], 1, 179)
    rad = _bounded_int(d["radius_ft"], 10, 100000)
    spd = _bounded_int(d["speed_mph"], 5, 100)
    ep = _bounded_int(d["e_pct"], 0, 12)
    pi_sta = _bounded_int(d["station_pi_ft"], 0, 1000000)
    if None in (delta, rad, spd, ep, pi_sta):
        return u.inv(tid, "bad_int")
    assert delta is not None and rad is not None and spd is not None and ep is not None and pi_sta is not None

    dr = math.radians(delta)
    hr = dr / 2.0
    cos_h = math.cos(hr)
    if cos_h <= 0.0:
        return u.inv(tid, "bad_int")

    t_ft = _dec_he(rad * math.tan(hr))
    l_ft = _dec_he(rad * dr)
    lc_ft = _dec_he(2.0 * rad * math.sin(hr))
    e_ft = _dec_he(rad * (1.0 / cos_h - 1.0))
    m_ft = _dec_he(rad * (1.0 - cos_h))
    pc = pi_sta - t_ft
    pt = pc + l_ft

    # Physical/geometric invariants for any circular curve with 1 <= delta <= 179 deg
    if not (t_ft >= 0 and 0 <= lc_ft <= l_ft + 1 and 0 <= m_ft <= rad and e_ft >= m_ft and pt - pc == l_ft):
        return u.inv(tid, "bad_int")

    return {
        "task_id": tid,
        "status": "valid",
        "T_ft": t_ft,
        "L_ft": l_ft,
        "LC_ft": lc_ft,
        "E_ft": e_ft,
        "M_ft": m_ft,
        "pc_station_ft": pc,
        "pt_station_ft": pt,
        "chord_deflection_cdeg": delta * 50,
        "runoff_length_ft": 48 * ep,
        "design_speed_mph": spd,
    }


def _verify_plumbing(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    occ = _clean_str(d["occupancy"], 16)
    m_occ = _bounded_int(d["male_occ"], 0, 100000)
    f_occ = _bounded_int(d["female_occ"], 0, 100000)
    if occ is None:
        return u.inv(tid, "bad_occ")
    if m_occ is None or f_occ is None:
        return u.inv(tid, "bad_int")
    table = {
        "A": (125, 200, 0, 500),
        "B": (25, 40, 0, 100),
        "E": (50, 75, 0, 100),
        "F": (50, 75, 100, 100),
        "I": (50, 75, 100, 100),
        "M": (75, 100, 0, 250),
        "R": (20, 20, 20, 100),
        "S": (100, 100, 100, 500),
        "U": (50, 75, 0, 200),
    }
    if occ not in table:
        return u.inv(tid, "bad_occ")
    wcr, lavr, shr, fpr = table[occ]
    cdiv = lambda n, r: 0 if (n == 0 or r == 0) else math.ceil(Fraction(n, r))
    mwc = cdiv(m_occ, wcr)
    fwc = cdiv(f_occ, wcr)
    tot = m_occ + f_occ
    return {
        "task_id": tid,
        "status": "valid",
        "male_wc": mwc,
        "female_wc": fwc,
        "total_wc": mwc + fwc,
        "max_urinals": (mwc * 2) // 3,
        "lavatories": cdiv(tot, lavr),
        "showers": cdiv(tot, shr),
        "drinking_fountains": cdiv(tot, fpr),
        "total_occupants": tot,
    }


def _verify_ibc5(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    ct = _clean_str(d["construction"], 8)
    occ = _clean_str(d["occupancy"], 4)
    fp = _bounded_int(d["frontage_pct"], 0, 100)
    sw = _bounded_int(d["street_width_ft"], 10, 200)
    sp = _bounded_int(d["sprinklered"], 0, 1)
    st = _bounded_int(d["stories"], 1, 100)
    ar = _bounded_int(d["proposed_area_sqft"], 1, 10000000)
    if ct is None or occ is None:
        return u.inv(tid, "bad_enum")
    if None in (fp, sw, sp, st, ar):
        return u.inv(tid, "bad_int")
    assert fp is not None and sw is not None and sp is not None and st is not None and ar is not None
    ct_tbl = {
        "IA": (40, 640, 100000), "IB": (12, 180, 60000), "IIA": (12, 180, 50000),
        "IIB": (6, 90, 30000), "IIIA": (6, 90, 30000), "IIIB": (4, 75, 20000),
        "IVA": (5, 80, 30000), "IVB": (4, 70, 20000), "VA": (3, 60, 20000),
        "VB": (2, 50, 12000),
    }
    oc_tbl = {
        "A": (60, 70, 40), "B": (100, 100, 100), "E": (80, 85, 80),
        "F": (100, 100, 60), "I": (60, 75, 60), "M": (80, 80, 80),
        "R": (100, 95, 60), "S": (90, 90, 60), "U": (100, 100, 80),
    }
    if ct not in ct_tbl or occ not in oc_tbl:
        return u.inv(tid, "bad_enum")
    bs, bh, ba = ct_tbl[ct]
    sm, hm, am = oc_tbl[occ]
    allow_st = max(1, math.floor(Fraction(bs * sm, 100)))
    allow_ht = max(10, math.floor(Fraction(bh * hm, 100)))
    base_area = math.floor(Fraction(ba * am, 100))
    inc = max(0, min(50, _q_he(max(0, fp - 25) * sw, 30)))
    sf = 3 if sp == 1 else 1
    allow_area = _q_he(base_area * (100 + inc) * sf, 100)
    s_ppm = min(1000000, _q_he(st * 1000000, allow_st))
    a_ppm = min(1000000, _q_he(ar * 1000000, allow_area))
    return {
        "task_id": tid,
        "status": "valid",
        "allowable_stories": allow_st,
        "allowable_height_ft": allow_ht,
        "base_area_sqft": base_area,
        "frontage_increase_pct": inc,
        "sprinkler_factor": sf,
        "allowable_area_sqft": allow_area,
        "stories_ratio_ppm": s_ppm,
        "area_ratio_ppm": a_ppm,
        "compliant": int(st <= allow_st and ar <= allow_area),
    }


def _verify_egress(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    load = _bounded_int(d["occupant_load"], 1, 100000)
    sp = _bounded_int(d["sprinklered"], 0, 1)
    sw = _bounded_int(d["stair_width_cin"], 0, 100000)
    dw = _bounded_int(d["door_width_cin"], 0, 100000)
    ex = _bounded_int(d["exits"], 1, 20)
    dg = _bounded_int(d["diagonal_ft"], 1, 10000)
    sep = _bounded_int(d["exit_sep_ft"], 0, 10000)
    if None in (load, sp, sw, dw, ex, dg, sep):
        return u.inv(tid, "bad_int")
    assert load is not None and sp is not None and sw is not None and dw is not None
    assert ex is not None and dg is not None and sep is not None
    req_sw = load * (20 if sp == 1 else 30)
    req_dw = load * (15 if sp == 1 else 20)
    req_ex = 1 if load <= 49 else (2 if load <= 500 else (3 if load <= 1000 else 4))
    min_sep = _q_he(dg, 3 if sp == 1 else 2)
    s_ok = int(sw >= req_sw)
    d_ok = int(dw >= req_dw)
    e_ok = int(ex >= req_ex)
    p_ok = int(sep >= min_sep)
    return {
        "task_id": tid,
        "status": "valid",
        "stair_required_cin": req_sw,
        "door_required_cin": req_dw,
        "stair_ok": s_ok,
        "door_ok": d_ok,
        "required_exits": req_ex,
        "exits_ok": e_ok,
        "min_exit_sep_ft": min_sep,
        "sep_ok": p_ok,
        "compliant": int(s_ok == 1 and d_ok == 1 and e_ok == 1 and p_ok == 1),
    }


def _verify_fire(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    wr = _bounded_int(d["wall_rating_hr"], 1, 3)
    dr = _bounded_int(d["door_rating_min"], 0, 240)
    dt = _clean_str(d["damper_type"], 8)
    dm = _bounded_int(d["damper_rating_min"], 0, 240)
    if None in (wr, dr, dm):
        return u.inv(tid, "bad_int")
    if dt not in ("fire", "smoke"):
        return u.inv(tid, "bad_enum")
    assert wr is not None and dr is not None and dm is not None
    valid_rates = {20, 45, 90, 180}
    if dr not in valid_rates or dm not in valid_rates:
        return u.inv(tid, "bad_rate")
    req_door, req_damper = {1: (45, 20), 2: (90, 90), 3: (180, 180)}[wr]
    door_ok = int(dr >= req_door)
    damper_ok = int(dm >= req_damper and (wr == 1 or dt == "fire"))
    return {
        "task_id": tid,
        "status": "valid",
        "wall_rating_hr": wr,
        "door_rating_min": dr,
        "door_required_min": req_door,
        "door_ok": door_ok,
        "damper_required_min": req_damper,
        "damper_ok": damper_ok,
        "compliant": int(door_ok == 1 and damper_ok == 1),
    }


def _verify_corridor(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    rooms = d["rooms"]
    edges = d["edges"]
    exits = d["exits"]
    sprink = d["sprinklered"]
    if type(rooms) is not list or not (1 <= len(rooms) <= 40):
        return u.inv(tid, "bad_input")
    if type(edges) is not list or len(edges) > 60:
        return u.inv(tid, "bad_input")
    if type(exits) is not list or not (1 <= len(exits) <= 10):
        return u.inv(tid, "bad_input")
    if type(sprink) is not bool:
        return u.inv(tid, "bad_input")
    dead = _bounded_int(d["dead_end_ft"], 0, 5000)
    common = _bounded_int(d["common_path_ft"], 0, 5000)
    if dead is None or common is None:
        return u.inv(tid, "bad_input")

    room_ids: set[str] = set()
    nodes: set[str] = set()
    for r in rooms:
        rid = _clean_str(r, 24)
        if rid is None or rid in room_ids:
            return u.inv(tid, "bad_input")
        room_ids.add(rid)
        nodes.add(rid)

    graph: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for edge in edges:
        if type(edge) is not list or len(edge) != 3:
            return u.inv(tid, "bad_input")
        a = _clean_str(edge[0], 24)
        b = _clean_str(edge[1], 24)
        w = _bounded_int(edge[2], 1, 5000)
        if a is None or b is None or w is None or a == b:
            return u.inv(tid, "bad_input")
        nodes.add(a)
        nodes.add(b)
        graph[a].append((b, w))
        graph[b].append((a, w))

    exit_set: set[str] = set()
    pq: list[tuple[int, str]] = []
    dist: dict[str, int] = {}
    for ex in exits:
        eid = _clean_str(ex, 24)
        if eid is None or eid not in nodes or eid in exit_set:
            return u.inv(tid, "bad_input")
        exit_set.add(eid)
        dist[eid] = 0
        heapq.heappush(pq, (0, eid))

    # Multi-source binary-heap Dijkstra
    while pq:
        cost, cur = heapq.heappop(pq)
        if cost > dist.get(cur, 10**18):
            continue
        for nxt, w in graph.get(cur, ()):
            nc = cost + w
            if nc < dist.get(nxt, 10**18):
                dist[nxt] = nc
                heapq.heappush(pq, (nc, nxt))

    shortest: dict[str, int] = {}
    unreach: list[str] = []
    for rid in sorted(room_ids):
        if rid in dist:
            shortest[rid] = dist[rid]
        else:
            shortest[rid] = -1
            unreach.append(rid)

    max_d = max((v for v in shortest.values() if v >= 0), default=0)
    cl, tl, dl = (100, 300, 50) if sprink else (75, 200, 20)
    c_ok = common <= cl
    t_ok = (not unreach) and max_d <= tl
    d_ok = dead <= dl
    return {
        "task_id": tid,
        "status": "valid",
        "limits": {"common": cl, "travel": tl, "dead_end": dl},
        "shortest_ft": shortest,
        "max_travel_ft": max_d,
        "unreachable": unreach,
        "checks": {"common": c_ok, "travel": t_ok, "dead_end": d_ok},
        "compliant": c_ok and t_ok and d_ok,
    }


def _verify_envelope(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    cz = _bounded_int(d["climate_zone"], 1, 8)
    ref = _bounded_int(d["baseline_ua_milli"], 0, 10**12)
    asms = d["assemblies"]
    if cz is None or ref is None or type(asms) is not list or not (1 <= len(asms) <= 30):
        return u.inv(tid, "bad_input")
    valid_kinds = ("roof", "wall", "slab_edge", "fenestration")
    acc: dict[str, int] = defaultdict(int)
    for row in asms:
        if type(row) is not list or len(row) != 3:
            return u.inv(tid, "bad_input")
        kind = row[0]
        if type(kind) is not str or kind not in valid_kinds:
            return u.inv(tid, "bad_input")
        area = _bounded_int(row[1], 1, 200000)
        um = _bounded_int(row[2], 1, 5000)
        if area is None or um is None:
            return u.inv(tid, "bad_input")
        acc[kind] += area * um
    by_kind = {k: acc[k] for k in valid_kinds if acc[k] > 0}
    prop = sum(by_kind.values())
    return {
        "task_id": tid,
        "status": "valid",
        "climate_zone": cz,
        "ua_prop_milli": prop,
        "ua_ref_milli": ref,
        "margin_milli": ref - prop,
        "by_kind_milli": by_kind,
        "compliant": prop <= ref,
    }


def _verify_voltvar(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    s = _bounded_int(d["s_kva"], 1, 100000)
    p = _bounded_int(d["p_kw"], 0, 100000)
    v = _bounded_int(d["v_milli"], 500, 1500)
    f = _bounded_int(d["f_milli"], 55000, 65000)
    v1 = _bounded_int(d["v1_milli"], 500, 1500)
    v2 = _bounded_int(d["v2_milli"], 500, 1500)
    v3 = _bounded_int(d["v3_milli"], 500, 1500)
    v4 = _bounded_int(d["v4_milli"], 500, 1500)
    qmax = _bounded_int(d["qmax_kvar"], 0, 100000)
    fs = _bounded_int(d["f_start_milli"], 55000, 65000)
    fe = _bounded_int(d["f_end_milli"], 55000, 65000)
    pmin = _bounded_int(d["p_min_kw"], 0, 100000)
    if any(x is None for x in (s, p, v, f, v1, v2, v3, v4, qmax, fs, fe, pmin)):
        return u.inv(tid, "bad_input")
    assert s is not None and p is not None and v is not None and f is not None
    assert v1 is not None and v2 is not None and v3 is not None and v4 is not None
    assert qmax is not None and fs is not None and fe is not None and pmin is not None
    if not (v1 < v2 <= v3 < v4) or not (fs < fe) or p > s or pmin > p or qmax > s:
        return u.inv(tid, "bad_input")
    if v <= v1:
        q = qmax
    elif v < v2:
        q = _q_he(qmax * (v2 - v), v2 - v1)
    elif v <= v3:
        q = 0
    elif v < v4:
        q = -_q_he(qmax * (v - v3), v4 - v3)
    else:
        q = -qmax
    if f <= fs:
        po = p
    elif f >= fe:
        po = pmin
    else:
        po = p - _q_he((p - pmin) * (f - fs), fe - fs)
    return {
        "task_id": tid,
        "status": "valid",
        "q_kvar": q,
        "p_kw": po,
        "within_kva": po * po + q * q <= s * s,
        "curtailed": po < p,
    }


def _verify_harmonics(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    i1 = _bounded_int(d["i1_a"], 1, 100000)
    isc = _bounded_int(d["isc_a"], 100, 10000000)
    il = _bounded_int(d["il_a"], 1, 100000)
    har = d["harmonics"]
    if i1 is None or isc is None or il is None or type(har) is not list or not (1 <= len(har) <= 49):
        return u.inv(tid, "bad_input")
    if isc <= il:
        return u.inv(tid, "bad_input")
    parsed: dict[int, int] = {}
    for pair in har:
        if type(pair) is not list or len(pair) != 2:
            return u.inv(tid, "bad_input")
        h = _bounded_int(pair[0], 2, 50)
        cur = _bounded_int(pair[1], 0, 100000)
        if h is None or cur is None or h in parsed:
            return u.inv(tid, "bad_input")
        parsed[h] = cur
    ratio = Fraction(isc, il)
    if ratio < 20:
        lims = (50, 40, 20, 15, 6, 3)
    elif ratio < 50:
        lims = (80, 70, 35, 25, 10, 5)
    elif ratio < 100:
        lims = (120, 100, 45, 40, 15, 7)
    elif ratio < 1000:
        lims = (150, 120, 55, 50, 20, 10)
    else:
        lims = (200, 150, 70, 60, 25, 14)

    rss_sq = sum(c * c for c in parsed.values())
    tdd = _q_he(math.isqrt(rss_sq * 1000000), il)
    viol: list[int] = []
    for h in sorted(parsed):
        cur = parsed[h]
        band = 1 if h < 11 else (2 if h < 17 else (3 if h < 23 else (4 if h < 35 else 5)))
        lim = _q_he(lims[band], 4) if h % 2 == 0 else lims[band]
        if _q_he(1000 * cur, il) > lim:
            viol.append(h)

    weighted = i1 * i1 + sum(h * h * c * c for h, c in parsed.items())
    kx100 = _q_he(100 * weighted, i1 * i1 + rss_sq)
    k_rating = next((r for r in (1, 4, 9, 13, 20, 26, 40, 50) if 100 * r >= kx100), 50)
    return {
        "task_id": tid,
        "status": "valid",
        "tdd_tenths_pct": tdd,
        "tdd_limit_tenths": lims[0],
        "individual_violations": viol,
        "tdd_ok": tdd <= lims[0],
        "individual_ok": len(viol) == 0,
        "k_factor_x100": kx100,
        "k_rating": k_rating,
        "compliant": tdd <= lims[0] and len(viol) == 0,
    }


def _verify_substation(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    rho = _bounded_int(d["rho_ohmm"], 10, 100000)
    rho_s = _bounded_int(d["rho_s_ohmm"], 10, 100000)
    cs = _bounded_int(d["cs_x1000"], 100, 1000)
    tf = _bounded_int(d["tf_ms"], 10, 5000)
    gl = _bounded_int(d["grid_l_m"], 5, 500)
    gw = _bounded_int(d["grid_w_m"], 5, 500)
    nx = _bounded_int(d["nx"], 2, 60)
    ny = _bounded_int(d["ny"], 2, 60)
    nr = _bounded_int(d["n_rods"], 0, 100)
    rlen = _bounded_int(d["rod_len_m"], 0, 50)
    fa = _bounded_int(d["if_a"], 100, 100000)
    if any(x is None for x in (rho, rho_s, cs, tf, gl, gw, nx, ny, nr, rlen, fa)):
        return u.inv(tid, "bad_input")
    assert rho is not None and rho_s is not None and cs is not None and tf is not None
    assert gl is not None and gw is not None and nx is not None and ny is not None
    assert nr is not None and rlen is not None and fa is not None
    if nr > 0 and rlen < 1:
        return u.inv(tid, "bad_input")
    lt = nx * gw + ny * gl + nr * rlen
    sq = math.isqrt(20 * gl * gw)
    rg = _q_he(rho * 1000 * (sq + lt), lt * sq)
    gpr = _q_he(fa * rg, 1000)
    rt = math.isqrt(tf * 1000)
    touch = _q_he((2000000 + 3 * cs * rho_s) * 58, rt)
    step = _q_he((2000000 + 12 * cs * rho_s) * 58, rt)
    ki = 644 + 148 * max(nx, ny)
    km = 1000 + _q_he(1000 * max(gl, gw), min(nx, ny) * 20)
    ks = 1000 + _q_he(1000 * rlen, max(gl, gw))
    em = _q_he(rho * fa * km * ki, lt * 1000)
    es = _q_he(rho * fa * ks * ki, max(1, lt // 2) * 1000)
    return {
        "task_id": tid,
        "status": "valid",
        "etouch50_mv": touch,
        "estep50_mv": step,
        "rg_mohm": rg,
        "gpr_v": gpr,
        "em_mv": em,
        "es_mv": es,
        "mesh_margin_mv": touch - em,
        "step_margin_mv": step - es,
        "mesh_ok": em < touch,
        "step_ok": es < step,
        "compliant": em < touch and es < step,
    }


def _verify_ro(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    bounds = (
        ("tds_mg_l", 100, 50000), ("perm_tds_mg_l", 0, 50000), ("temp_c", 0, 60),
        ("area_sqft", 1, 100000), ("pressure_psi", 50, 1500), ("feed_gpd", 1, 2000000),
        ("perm_gpd", 0, 2000000), ("spec_gfd", 1, 100),
    )
    vals: dict[str, int] = {}
    for k, lo, hi in bounds:
        x = _bounded_int(d[k], lo, hi)
        if x is None:
            return u.inv(tid, "bad_value")
        vals[k] = x
    if vals["perm_gpd"] > vals["feed_gpd"] or vals["perm_tds_mg_l"] > vals["tds_mg_l"]:
        return u.inv(tid, "bad_value")
    pi = _q_he(vals["tds_mg_l"] * (vals["temp_c"] + 273) * 412, 10000000)
    rec = _q_he(vals["perm_gpd"] * 100, vals["feed_gpd"])
    flux = _q_he(vals["perm_gpd"], vals["area_sqft"])
    rej = _q_he((vals["tds_mg_l"] - vals["perm_tds_mg_l"]) * 100, vals["tds_mg_l"])
    return {
        "task_id": tid,
        "status": "valid",
        "osmotic_pressure_psi": pi,
        "net_driving_pressure_psi": vals["pressure_psi"] - pi,
        "recovery_pct": rec,
        "flux_gfd": flux,
        "flux_ok": flux <= vals["spec_gfd"],
        "salt_rejection_pct": rej,
    }


def _verify_rusle(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    bounds = (
        ("r_x100", 1, 100000), ("k_x100", 1, 10000), ("ls_x100", 1, 100000),
        ("c_x100", 0, 100), ("p_x100", 0, 100), ("acres", 1, 1000000),
        ("fence_ft", 0, 1000000), ("fence_limit_ft", 1, 1000000),
    )
    vals: dict[str, int] = {}
    for k, lo, hi in bounds:
        x = _bounded_int(d[k], lo, hi)
        if x is None:
            return u.inv(tid, "bad_value")
        vals[k] = x
    prod = vals["r_x100"] * vals["k_x100"] * vals["ls_x100"] * vals["c_x100"] * vals["p_x100"]
    return {
        "task_id": tid,
        "status": "valid",
        "soil_loss_tons_per_acre_yr_x100": _q_he(prod, 100000000),
        "basin_volume_cuft": vals["acres"] * 3600,
        "fence_ok": vals["fence_ft"] <= vals["fence_limit_ft"],
    }


def _verify_sabine(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    bounds = (
        ("volume_cuft", 1, 10000000), ("surface_sqft", 1, 10000000),
        ("a500_x100", 1, 100), ("a1000_x100", 1, 100), ("a2000_x100", 1, 100),
    )
    vals: dict[str, int] = {}
    for k, lo, hi in bounds:
        x = _bounded_int(d[k], lo, hi)
        if x is None:
            return u.inv(tid, "bad_value")
        vals[k] = x
    r500 = _q_he(490 * vals["volume_cuft"], vals["surface_sqft"] * vals["a500_x100"])
    r1000 = _q_he(490 * vals["volume_cuft"], vals["surface_sqft"] * vals["a1000_x100"])
    r2000 = _q_he(490 * vals["volume_cuft"], vals["surface_sqft"] * vals["a2000_x100"])
    mx = max(r500, r1000, r2000)
    return {
        "task_id": tid,
        "status": "valid",
        "rt60_500_s_x100": r500,
        "rt60_1000_s_x100": r1000,
        "rt60_2000_s_x100": r2000,
        "max_rt60_s_x100": mx,
        "within_ansi": mx <= 60,
    }


def _verify_sewer(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    pipe_d = _bounded_int(d["pipe_diameter_in"], 1, 120)
    slope = _bounded_int(d["slope_x1000"], 0, 1000)
    if pipe_d is None or slope is None:
        return u.inv(tid, "bad_value")

    tot_pop = tot_edu = tot_gw = active_cnt = 0
    if "sewershed_rows" in d and d["sewershed_rows"] is not None:
        rows = d["sewershed_rows"]
        if type(rows) is not list or not (1 <= len(rows) <= 50):
            return u.inv(tid, "bad_value")
        for row in rows:
            if type(row) is not list or len(row) != 4:
                return u.inv(tid, "bad_value")
            pop = _bounded_int(row[0], 0, 10000000)
            edu = _bounded_int(row[1], 0, 10000000)
            gw = _bounded_int(row[2], 0, 100000000)
            act = row[3]
            if pop is None or edu is None or gw is None or type(act) is not bool:
                return u.inv(tid, "bad_value")
            if act:
                tot_pop += pop
                tot_edu += edu
                tot_gw += gw
                active_cnt += 1
    else:
        parsed = _parse_csv_table(d.get("sewershed_csv"), ("population", "edu", "groundwater_gpd", "active"), 50)
        if parsed is None or not (1 <= len(parsed) <= 50):
            return u.inv(tid, "bad_value")
        for row in parsed:
            pop = _csv_cell_int(row[0], 0, 10000000)
            edu = _csv_cell_int(row[1], 0, 10000000)
            gw = _csv_cell_int(row[2], 0, 100000000)
            act = _csv_cell_bool(row[3])
            if pop is None or edu is None or gw is None or act is None:
                return u.inv(tid, "bad_value")
            if act:
                tot_pop += pop
                tot_edu += edu
                tot_gw += gw
                active_cnt += 1

    if active_cnt < 1 or tot_pop < 1:
        return u.inv(tid, "bad_value")
    pf = 100 + _q_he(1400000, 4000 + math.isqrt(tot_pop * 1000))
    avg = tot_pop * 80 + tot_edu * 200 + tot_gw
    peak_mgd = _q_he(avg * pf, 100000)
    vel = _q_he(avg * pf * 65088, 229442535 * pipe_d * pipe_d)
    return {
        "task_id": tid,
        "status": "valid",
        "avg_daily_flow_gpd": avg,
        "groundwater_iii_gpd": tot_gw,
        "harmon_pf_x100": pf,
        "peak_flow_mgd_x1000": peak_mgd,
        "velocity_fps_x100": vel,
        "scour_ok": vel >= 200,
        "slope_ok": slope >= 4,
    }


def _verify_scrubber(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    bounds = (
        ("gas_acfm", 1, 1000000), ("liquid_gpm", 0, 100000), ("fp", 1, 1000),
        ("henry_k_x100", 1, 100000), ("hog_x10", 1, 100000), ("nog_x10", 1, 100000),
        ("diam_x10", 1, 1000),
    )
    vals: dict[str, int] = {}
    for k, lo, hi in bounds:
        x = _bounded_int(d[k], lo, hi)
        if x is None:
            return u.inv(tid, "bad_value")
        vals[k] = x
    gas, liq = vals["gas_acfm"], vals["liquid_gpm"]
    x_1000 = _q_he(liq * 5000 * 347, gas * 450)
    v_flood = _q_he(math.isqrt(267900000 // vals["fp"]) * 100, 100 + x_1000)
    if v_flood < 1:
        return u.inv(tid, "bad_value")
    d10 = vals["diam_x10"]
    actual = _q_he(gas * 45200, 213 * d10 * d10)
    flood_pct = _q_he(actual * 100, v_flood)
    v_des = _q_he(v_flood * 70, 100)
    if v_des < 1:
        return u.inv(tid, "bad_value")
    gas_cfs = _q_he(gas * 100, 60)
    area = _q_he(gas_cfs * 100, v_des)
    d2 = _q_he(400 * area * 113, 355)
    return {
        "task_id": tid,
        "status": "valid",
        "flood_pct": flood_pct,
        "flood_ok": flood_pct <= 70,
        "tower_height_ft_x100": vals["hog_x10"] * vals["nog_x10"],
        "diameter_ft_x100": math.isqrt(d2) if d2 > 0 else 0,
        "henry_k_x100": vals["henry_k_x100"],
    }


def _verify_tms402(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    bounds = (
        ("h_in", 1, 2000), ("t_in", 1, 500), ("d_in", 1, 500), ("P_lb", 0, 100000000),
        ("Mu_lb_in", 0, 10000000000), ("As_mil", 1, 100000), ("fy_psi", 1000, 200000), ("f_m_psi", 100, 20000),
    )
    vals: dict[str, int] = {}
    for k, lo, hi in bounds:
        x = _bounded_int(d[k], lo, hi)
        if x is None:
            return u.inv(tid, "bad_input")
        vals[k] = x
    h, t, de, p_lb, mu, as_m, fy, fm = (
        vals["h_in"], vals["t_in"], vals["d_in"], vals["P_lb"],
        vals["Mu_lb_in"], vals["As_mil"], vals["fy_psi"], vals["f_m_psi"],
    )
    em = 900 * fm
    n = max(1, _q_he(29000000, em))
    sc = 1000000
    q_sc = _q_he(n * as_m * sc, 12000 * de)
    k_sc = max(0, math.isqrt(q_sc * q_sc + 2 * q_sc * sc) - q_sc)
    kd = k_sc * de
    diff = de * sc - kd
    icr = _q_he(12 * kd * kd * kd, 3 * sc * sc * sc) + _q_he(n * as_m * diff * diff, 1000 * sc * sc)
    if icr <= 0:
        return u.inv(tid, "bad_input")
    pcr = _q_he(10 * em * icr, h * h)
    if pcr <= p_lb:
        return u.inv(tid, "bad_input")
    m_mag = _q_he(mu * pcr, pcr - p_lb)
    mn = _q_he(as_m * fy * de, 1000)
    return {
        "task_id": tid,
        "status": "valid",
        "slenderness_x100": _q_he(h * 100, t),
        "i_cr_in4": icr,
        "m_magnified_lb_in": m_mag,
        "mn_lb_in": mn,
        "mn_ok": mn >= m_mag,
    }


def _verify_dga(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    keys = ("h2_ppm", "ch4_ppm", "c2h2_ppm", "c2h4_ppm", "c2h6_ppm")
    vals: dict[str, int] = {}
    for k in keys:
        x = _bounded_int(d[k], 0, 1000000)
        if x is None:
            return u.inv(tid, "bad_input")
        vals[k] = x
    denom = vals["ch4_ppm"] + vals["c2h4_ppm"] + vals["c2h2_ppm"]
    if denom <= 0:
        return u.inv(tid, "bad_input")
    pc4 = _q_he(vals["ch4_ppm"] * 10000, denom)
    pe4 = _q_he(vals["c2h4_ppm"] * 10000, denom)
    pa2 = _q_he(vals["c2h2_ppm"] * 10000, denom)
    if pa2 >= 1300:
        fault = "D2" if pa2 >= 2900 else "D1"
    elif pe4 >= 5000:
        fault = "T3"
    elif pc4 >= 5000:
        fault = "PD" if pa2 < 200 else "T1"
    else:
        fault = "T2"
    tdcg = sum(vals.values())
    cond = 1 if tdcg <= 720 else (2 if tdcg <= 1920 else (3 if tdcg <= 4630 else 4))
    return {
        "task_id": tid,
        "status": "valid",
        "pct_ch4_x100": pc4,
        "pct_c2h4_x100": pe4,
        "pct_c2h2_x100": pa2,
        "duval_fault": fault,
        "tdcg_ppm": tdcg,
        "tdcg_condition": cond,
    }


def _verify_uav(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    bounds = (
        ("mtow_g", 1000, 50000000), ("wing_cm2", 100, 10000000), ("clmax_milli", 100, 3000),
        ("ld_ratio", 1, 100), ("thrust_n", 1, 10000000), ("speed_mps", 1, 300),
        ("battery_wh", 0, 10000000), ("eta_permille", 1, 1000),
        ("sfc_g_per_kwh", 1, 10000), ("fuel_g", 0, 10000000),
    )
    vals: dict[str, int] = {}
    for k, lo, hi in bounds:
        x = _bounded_int(d[k], lo, hi)
        if x is None:
            return u.inv(tid, "bad_input")
        vals[k] = x
    wt = _q_he(vals["mtow_g"] * 981, 100000)
    if wt <= 0:
        return u.inv(tid, "bad_input")
    vs = math.isqrt(_q_he(2 * wt * 100000000000000, 1225 * vals["wing_cm2"] * vals["clmax_milli"]))
    wl = _q_he(wt * 10000, vals["wing_cm2"])
    margin = vals["thrust_n"] - _q_he(wt, vals["ld_ratio"])
    pw = _q_he(wt * vals["speed_mps"] * 1000, vals["ld_ratio"] * vals["eta_permille"])
    if pw <= 0:
        return u.inv(tid, "bad_input")
    end_e = _q_he(vals["battery_wh"] * 60, pw)
    rng_e = _q_he(vals["speed_mps"] * end_e * 60, 1000)
    fuel_wh = _q_he(vals["fuel_g"] * 1000, vals["sfc_g_per_kwh"])
    end_f = _q_he(fuel_wh * 60, pw)
    rng_f = _q_he(vals["speed_mps"] * end_f * 60, 1000)
    return {
        "task_id": tid,
        "status": "valid",
        "stall_speed_cm_s": vs,
        "wing_loading_pa": wl,
        "climb_margin_n": margin,
        "electric_endurance_min": end_e,
        "electric_range_km": rng_e,
        "fuel_endurance_min": end_f,
        "fuel_range_km": rng_f,
    }


def _verify_ups(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    bounds = (
        ("load_kw", 1, 100000), ("pf_permille", 100, 1000), ("inv_eff_permille", 100, 1000),
        ("aging_permille", 100, 1000), ("temp_permille", 100, 1000),
        ("cells_series", 1, 1000), ("cell_wh", 1, 100000), ("sla_min", 1, 100000),
    )
    vals: dict[str, int] = {}
    for k, lo, hi in bounds:
        x = _bounded_int(d[k], lo, hi)
        if x is None:
            return u.inv(tid, "bad_input")
        vals[k] = x
    dc = _q_he(vals["load_kw"] * 1000000000, vals["pf_permille"] * vals["inv_eff_permille"])
    if dc <= 0:
        return u.inv(tid, "bad_input")
    wpc = _q_he(dc, vals["cells_series"])
    usable = _q_he(vals["cells_series"] * vals["cell_wh"] * vals["aging_permille"] * vals["temp_permille"], 1000000)
    rt = _q_he(usable * 60, dc)
    return {
        "task_id": tid,
        "status": "valid",
        "dc_watts": dc,
        "dc_watts_per_cell": wpc,
        "usable_wh": usable,
        "runtime_min": rt,
        "sla_ok": rt >= vals["sla_min"],
    }


def _verify_soil(tid: str, d: dict[str, Any], u: _VerifierCtx) -> dict[str, Any]:
    hdr = ("p4", "p10", "p40", "p200", "ll", "pl", "organic")
    if "lab_csv" in d and d["lab_csv"] is not None:
        parsed = _parse_csv_table(d["lab_csv"], hdr, 5)
        if parsed is None or len(parsed) != 1:
            return u.inv(tid, "bad_input")
        row = parsed[0]
        p4 = _csv_cell_int(row[0], 0, 100)
        p10 = _csv_cell_int(row[1], 0, 100)
        p40 = _csv_cell_int(row[2], 0, 100)
        p200 = _csv_cell_int(row[3], 0, 100)
        ll = _csv_cell_int(row[4], 0, 100)
        pl = _csv_cell_int(row[5], 0, 100)
        organic = _csv_cell_bool(row[6])
    else:
        rows = d.get("soil_rows")
        if type(rows) is not list or len(rows) != 1 or type(rows[0]) is not dict:
            return u.inv(tid, "bad_input")
        rec = rows[0]
        p4 = _bounded_int(rec.get("p4"), 0, 100)
        p10 = _bounded_int(rec.get("p10"), 0, 100)
        p40 = _bounded_int(rec.get("p40"), 0, 100)
        p200 = _bounded_int(rec.get("p200"), 0, 100)
        ll = _bounded_int(rec.get("ll"), 0, 100)
        pl = _bounded_int(rec.get("pl"), 0, 100)
        organic = rec.get("organic")
        if type(organic) is not bool:
            organic = None

    if None in (p4, p10, p40, p200, ll, pl, organic):
        return u.inv(tid, "bad_input")
    assert p4 is not None and p10 is not None and p40 is not None and p200 is not None
    assert ll is not None and pl is not None and organic is not None
    if not (p4 >= p10 >= p40 >= p200) or pl > ll:
        return u.inv(tid, "bad_input")

    pi = ll - pl
    offset = pi * 100 - 73 * (ll - 20)
    sieve_pts = ((75, p200), (425, p40), (2000, p10), (4750, p4))
    diams: list[int] = []
    for target in (10, 30, 60):
        if p200 >= target:
            dv = _q_he(75 * target, p200 if p200 > 0 else 1)
        elif p4 <= target:
            dv = _q_he(4750 * target, p4 if p4 > 0 else 1)
        else:
            dv = 0
            for (s1, y1), (s2, y2) in zip(sieve_pts, sieve_pts[1:]):
                if y1 <= target <= y2:
                    if y1 == y2:
                        dv = s1
                    else:
                        dv = s1 + int(round(Fraction((target - y1) * (s2 - s1), y2 - y1)))
                    break
            if not (75 <= dv <= 4750):
                return u.inv(tid, "bad_input")
        diams.append(max(1, dv))

    d10, d30, d60 = diams
    cu = _q_he(d60 * 100, d10)
    cc = _q_he(d30 * d30 * 100, d10 * d60)
    # Mathematical domain invariants for monotone gradation curve
    if not (1 <= d10 <= d30 <= d60 and cu >= 100):
        return u.inv(tid, "bad_input")

    if p200 >= 50:
        if organic:
            uscs = "OH" if ll >= 50 else "OL"
        elif ll >= 50:
            uscs = "CH" if pi >= 20 else "MH"
        elif offset > 0:
            uscs = "CL" if pi >= 10 else ("CL-ML" if pi >= 4 else "ML")
        else:
            uscs = "ML"
    else:
        gravel = 100 - p4
        sand = p4 - p200
        if gravel >= sand:
            uscs = "GW" if (cu >= 400 and 100 <= cc <= 300) else "GP"
        else:
            uscs = "SW" if (cu >= 600 and 100 <= cc <= 300) else "SP"

    if p200 <= 35:
        if p200 <= 15 and p40 >= 25:
            aashto = "A-1"
        elif p200 <= 25 and p40 >= 15:
            aashto = "A-3"
        else:
            aashto = "A-2"
    elif ll <= 40:
        aashto = "A-4" if pi <= 10 else "A-6"
    elif pi <= 10:
        aashto = "A-5"
    else:
        aashto = "A-7-5" if pi <= ll - 30 else "A-7-6"

    fg = min(max(p200, 35), 75)
    gi = _q_he((fg - 35) * (200 + 5 * max(0, ll - 40)), 1000) + _q_he((fg - 15) * max(0, pi - 10), 100)
    return {
        "task_id": tid,
        "status": "valid",
        "cu_x100": cu,
        "cc_x100": cc,
        "pi": pi,
        "aline_offset_x100": offset,
        "uscs": uscs,
        "aashto": aashto,
        "group_index": gi,
    }


VERIFIERS = {
    "mfg-horizontal-circular-curve": _verify_curve,
    "mfg-ibc-ch29-plumbing-fixtures": _verify_plumbing,
    "mfg-ibc-ch5-allowable-height-area": _verify_ibc5,
    "mfg-ibc-egress-width-exit-sep": _verify_egress,
    "mfg-ibc-fire-barrier-opening-qa": _verify_fire,
    "mfg-ibc-travel-deadend-path-qa": _verify_corridor,
    "mfg-iecc-ua-envelope-tradeoff": _verify_envelope,
    "mfg-ieee1547-volt-var-q-curve": _verify_voltvar,
    "mfg-ieee519-harmonic-tdd-kfactor": _verify_harmonics,
    "mfg-ieee80-substation-step-touch": _verify_substation,
    "mfg-ro-membrane-recovery-osmotic": _verify_ro,
    "mfg-rusle-soil-loss-silt-fence": _verify_rusle,
    "mfg-sabine-rt60-acoustic-calc": _verify_sabine,
    "mfg-sanitary-sewer-harmon-peak": _verify_sewer,
    "mfg-scrubber-packed-htl-flood": _verify_scrubber,
    "mfg-tms402-masonry-wall-pm-qa": _verify_tms402,
    "mfg-transformer-dga-duval-rogers": _verify_dga,
    "mfg-uav-breguet-stall-wing-load": _verify_uav,
    "mfg-ups-battery-peukert-runtime": _verify_ups,
    "mfg-uscs-aashto-soil-classify": _verify_soil,
}



TITLE_TO_TASK: dict[str, str] = {
  "PI deflection angle Delta, radius R & design speed to horizontal curve & e": "mfg-horizontal-circular-curve",
  "Occupancy types & male/female occupant split to IBC Ch.29 minimum fixtures": "mfg-ibc-ch29-plumbing-fixtures",
  "Construction type (I..V), occupancy & perimeter frontage to IBC Ch.5 area": "mfg-ibc-ch5-allowable-height-area",
  "Floor occupant loads + stair/door widths to IBC egress capacity & separation": "mfg-ibc-egress-width-exit-sep",
  "BIM wall fire-ratings + hosted door/damper tags to IBC Table 716 opening QA": "mfg-ibc-fire-barrier-opening-qa",
  "Corridor graph & room-to-exit path lengths to IBC travel & dead-end audit": "mfg-ibc-travel-deadend-path-qa",
  "Building assembly areas & R/U-values to IECC / ASHRAE 90.1 UA_prop <= UA_ref": "mfg-iecc-ua-envelope-tradeoff",
  "Smart-inverter bus voltage trace + IEEE 1547 Category B curve to Q(V) & P(f)": "mfg-ieee1547-volt-var-q-curve",
  "PCC harmonic spectrum currents (h=1..50) + I_sc/I_L to IEEE 519 TDD & K-fac": "mfg-ieee519-harmonic-tdd-kfactor",
  "Substation soil resistivity, fault duration & grid L/W/rods to IEEE 80 GPR": "mfg-ieee80-substation-step-touch",
  "Feed TDS ions, temp C, membrane area & pressure to RO recovery % & flux GFD": "mfg-ro-membrane-recovery-osmotic",
  "Disturbed catchment R/K/LS/C/P inputs to RUSLE tons/acre/yr & sediment trap": "mfg-rusle-soil-loss-silt-fence",
  "Room volume + surface areas & octave NRC/alpha coefficients to Sabine RT60": "mfg-sabine-rt60-acoustic-calc",
  "Population/EDU sewershed CSV to Harmon peaking factor, I&I & min-slope QA": "mfg-sanitary-sewer-harmon-peak",
  "Gas/liquid scrubber flow rates, packing Fp & Henry's K to % flood & tower height": "mfg-scrubber-packed-htl-flood",
  "Reinforced CMU wall height, axial load, wind PSF & bar spacing to TMS 402 QA": "mfg-tms402-masonry-wall-pm-qa",
  "Power transformer oil DGA ppm (H2/CH4/C2H2/C2H4/C2H6) to Duval Triangle fault": "mfg-transformer-dga-duval-rogers",
  "UAV/aircraft MTOW, wing area S, Cl_max, L/D, SFC & fuel/Wh to stall & range": "mfg-uav-breguet-stall-wing-load",
  "Data-center IT kW, PF, inverter eff & battery kW/cell tables to UPS runtime min": "mfg-ups-battery-peukert-runtime",
  "Sieve gradation (#4/#10/#40/#200) & Atterberg LL/PL lab CSV to USCS & AASHTO": "mfg-uscs-aashto-soil-classify"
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
