#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-nec3005-trench-cover-depth."""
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
  "mfg-nec3005-trench-cover-depth": "mfg-nec3005-trench-cover-depth",
  "mfg-nec310-ampacity-derate-calc": "mfg-nec310-ampacity-derate-calc",
  "mfg-nec392-cable-tray-fill-wt": "mfg-nec392-cable-tray-fill-wt",
  "mfg-nec430-motor-branch-ocpd": "mfg-nec430-motor-branch-ocpd",
  "mfg-nec450-transformer-ocpd-kva": "mfg-nec450-transformer-ocpd-kva",
  "mfg-nec500-class1-div12-bom-qa": "mfg-nec500-class1-div12-bom-qa",
  "mfg-nec590-temp-jobsite-power": "mfg-nec590-temp-jobsite-power",
  "mfg-nec625-evse-load-mgmt-calc": "mfg-nec625-evse-load-mgmt-calc",
  "mfg-nec690-pv-rapid-shutdown-qa": "mfg-nec690-pv-rapid-shutdown-qa",
  "mfg-nfpa13-sprinkler-kfactor-qa": "mfg-nfpa13-sprinkler-kfactor-qa",
  "mfg-nfpa54-combustion-air-free": "mfg-nfpa54-combustion-air-free",
  "mfg-nfpa72-nac-vdrop-battery-ah": "mfg-nfpa72-nac-vdrop-battery-ah",
  "mfg-nfpa780-lightning-prot-qa": "mfg-nfpa780-lightning-prot-qa",
  "mfg-nfrc-window-iecc-envelope": "mfg-nfrc-window-iecc-envelope",
  "mfg-ocip-ccip-wrap-payroll-tie": "mfg-ocip-ccip-wrap-payroll-tie",
  "mfg-ppi-enr-escalation-adjust": "mfg-ppi-enr-escalation-adjust",
  "mfg-precon-crack-survey-index": "mfg-precon-crack-survey-index",
  "mfg-proctor-nuclear-density-qa": "mfg-proctor-nuclear-density-qa",
  "mfg-radiant-pex-loop-manifold": "mfg-radiant-pex-loop-manifold",
  "mfg-rebar-bar-schedule-tonnage": "mfg-rebar-bar-schedule-tonnage"
}
REQ_FIELDS = {
  "mfg-nec3005-trench-cover-depth": [
    "wiring",
    "surface",
    "gfci",
    "cover_in"
  ],
  "mfg-nec310-ampacity-derate-calc": [
    "amps",
    "ambient_c",
    "rooftop",
    "conductors"
  ],
  "mfg-nec392-cable-tray-fill-wt": [
    "ods",
    "counts",
    "wts",
    "tray",
    "width_in",
    "single"
  ],
  "mfg-nec430-motor-branch-ocpd": [
    "hp",
    "voltage",
    "phase",
    "code_letter"
  ],
  "mfg-nec450-transformer-ocpd-kva": [
    "kva",
    "primary_v",
    "secondary_v",
    "phase"
  ],
  "mfg-nec500-class1-div12-bom-qa": [
    "hazard_class",
    "seal_distance_in",
    "nema_rating",
    "conduits_sealed",
    "conduits_required",
    "bonding_ok"
  ],
  "mfg-nec590-temp-jobsite-power": [
    "receptacles",
    "gfci_receptacles",
    "cord_ampacity_a",
    "load_a",
    "vdrop_pct_x100",
    "support_ok"
  ],
  "mfg-nec625-evse-load-mgmt-calc": [
    "num_chargers",
    "charger_amps",
    "breaker_amps",
    "service_amps",
    "existing_load_amps",
    "alms_cap_amps"
  ],
  "mfg-nec690-pv-rapid-shutdown-qa": [
    "panels",
    "voc_x10",
    "vmax_x10",
    "isc_x10",
    "cond_a",
    "ocpd_a",
    "bus_a",
    "main_a",
    "pv_a",
    "rsd_s"
  ],
  "mfg-nfpa13-sprinkler-kfactor-qa": [
    "heads",
    "k_x10",
    "p_x100",
    "req_q_x10",
    "hazen_loss_x100",
    "elev_loss_x100",
    "supply_x100",
    "resid_x100"
  ],
  "mfg-nfpa54-combustion-air-free": [
    "btu_per_hr",
    "room_volume_cuft"
  ],
  "mfg-nfpa72-nac-vdrop-battery-ah": [
    "supervisory_ma",
    "alarm_ma",
    "alarm_minutes",
    "supply_voltage_mv",
    "wire_resistance_ohm"
  ],
  "mfg-nfpa780-lightning-prot-qa": [
    "perimeter_ft",
    "perimeter_terminals",
    "ridge_ft",
    "ridge_terminals",
    "down_conductors",
    "ground_bonded"
  ],
  "mfg-nfrc-window-iecc-envelope": [
    "climate_zone"
  ],
  "mfg-ocip-ccip-wrap-payroll-tie": [
    "credit_rate_bps"
  ],
  "mfg-ppi-enr-escalation-adjust": [
    "base_bid_cents",
    "unbought_cents",
    "index_base",
    "index_current",
    "deadband_bps"
  ],
  "mfg-precon-crack-survey-index": [
    "demo_date",
    "photos"
  ],
  "mfg-proctor-nuclear-density-qa": [
    "mdd_kg_m3",
    "opt_moisture_bp",
    "min_compaction_bp"
  ],
  "mfg-radiant-pex-loop-manifold": [
    "room_area_sqft",
    "heat_load_btu",
    "spacing_in",
    "delta_t_f",
    "max_loop_ft"
  ],
  "mfg-rebar-bar-schedule-tonnage": [
    "bars"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-nec3005-trench-cover-depth": [
    "cover_in",
    "gfci",
    "surface",
    "wiring"
  ],
  "mfg-nec310-ampacity-derate-calc": [
    "ambient_c",
    "amps",
    "conductors",
    "rooftop"
  ],
  "mfg-nec392-cable-tray-fill-wt": [
    "counts",
    "ods",
    "single",
    "tray",
    "width_in",
    "wts"
  ],
  "mfg-nec430-motor-branch-ocpd": [
    "code_letter",
    "hp",
    "phase",
    "voltage"
  ],
  "mfg-nec450-transformer-ocpd-kva": [
    "kva",
    "phase",
    "primary_v",
    "secondary_v"
  ],
  "mfg-nec500-class1-div12-bom-qa": [
    "bonding_ok",
    "conduits_required",
    "conduits_sealed",
    "hazard_class",
    "nema_rating",
    "seal_distance_in"
  ],
  "mfg-nec590-temp-jobsite-power": [
    "cord_ampacity_a",
    "gfci_receptacles",
    "load_a",
    "receptacles",
    "support_ok",
    "vdrop_pct_x100"
  ],
  "mfg-nec625-evse-load-mgmt-calc": [
    "alms_cap_amps",
    "breaker_amps",
    "charger_amps",
    "existing_load_amps",
    "num_chargers",
    "service_amps"
  ],
  "mfg-nec690-pv-rapid-shutdown-qa": [
    "bus_a",
    "cond_a",
    "isc_x10",
    "main_a",
    "ocpd_a",
    "panels",
    "pv_a",
    "rsd_s",
    "vmax_x10",
    "voc_x10"
  ],
  "mfg-nfpa13-sprinkler-kfactor-qa": [
    "elev_loss_x100",
    "hazen_loss_x100",
    "heads",
    "k_x10",
    "p_x100",
    "req_q_x10",
    "resid_x100",
    "supply_x100"
  ],
  "mfg-nfpa54-combustion-air-free": [
    "btu_per_hr",
    "room_volume_cuft"
  ],
  "mfg-nfpa72-nac-vdrop-battery-ah": [
    "alarm_ma",
    "alarm_minutes",
    "supervisory_ma",
    "supply_voltage_mv",
    "wire_resistance_ohm"
  ],
  "mfg-nfpa780-lightning-prot-qa": [
    "down_conductors",
    "ground_bonded",
    "perimeter_ft",
    "perimeter_terminals",
    "ridge_ft",
    "ridge_terminals"
  ],
  "mfg-nfrc-window-iecc-envelope": [
    "climate_zone",
    "fenestration",
    "fenestration_csv"
  ],
  "mfg-ocip-ccip-wrap-payroll-tie": [
    "credit_rate_bps",
    "payroll",
    "payroll_csv"
  ],
  "mfg-ppi-enr-escalation-adjust": [
    "base_bid_cents",
    "deadband_bps",
    "index_base",
    "index_current",
    "unbought_cents"
  ],
  "mfg-precon-crack-survey-index": [
    "demo_date",
    "photos"
  ],
  "mfg-proctor-nuclear-density-qa": [
    "mdd_kg_m3",
    "min_compaction_bp",
    "opt_moisture_bp",
    "samples",
    "samples_csv"
  ],
  "mfg-radiant-pex-loop-manifold": [
    "delta_t_f",
    "heat_load_btu",
    "max_loop_ft",
    "room_area_sqft",
    "spacing_in"
  ],
  "mfg-rebar-bar-schedule-tonnage": [
    "bars"
  ]
}.items()}
CSV_MODES = {
  "mfg-nfrc-window-iecc-envelope": [
    "fenestration",
    "fenestration_csv"
  ],
  "mfg-ocip-ccip-wrap-payroll-tie": [
    "payroll",
    "payroll_csv"
  ],
  "mfg-proctor-nuclear-density-qa": [
    "samples",
    "samples_csv"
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
    def fn_check_nec3005(tid, d, u):
        wiring = u.str_id(d.get("wiring"), 20)
        base_depths = {"rmc": 6, "pvc": 18, "direct": 24}
        if wiring not in base_depths:
            return u.inv(tid, "bad_wiring")
        surf = u.str_id(d.get("surface"), 20)
        if surf not in ("normal", "driveway", "highway", "slab"):
            return u.inv(tid, "bad_surface")
        gfci = d.get("gfci")
        if type(gfci) is not bool:
            return u.inv(tid, "bad_gfci")
        actual = u.int_in(d.get("cover_in"), 0, 120)
        if actual is None:
            return u.inv(tid, "bad_cover")
        # Independent NEC 300.5 matrix lookup by (wiring, surface, gfci).
        min_cov = base_depths[wiring]
        if surf == "highway":
            min_cov = max(min_cov, 24)
        elif surf == "slab":
            min_cov = max(min_cov, 12)
        elif surf == "driveway" and wiring == "direct":
            min_cov = 12 if gfci else 18
        elif surf == "normal" and wiring == "direct" and gfci:
            min_cov = min(min_cov, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "min_cover_in": min_cov,
            "adequate": actual >= min_cov,
            "margin_in": actual - min_cov,
        }

    def fn_check_nec310(tid, d, u):
        load_a = u.int_in(d.get("amps"), 1, 2000)
        if load_a is None:
            return u.inv(tid, "bad_amps")
        amb_c = u.int_in(d.get("ambient_c"), -20, 80)
        if amb_c is None:
            return u.inv(tid, "bad_amb")
        is_roof = d.get("rooftop")
        if type(is_roof) is not bool:
            return u.inv(tid, "bad_roof")
        n_cond = u.int_in(d.get("conductors"), 1, 100)
        if n_cond is None:
            return u.inv(tid, "bad_cond")
        eff_c = amb_c + (33 if is_roof else 0)
        temp_tiers = (
            (30, 100), (35, 94), (40, 88), (45, 82), (50, 75),
            (55, 67), (60, 61), (65, 58), (70, 50), (75, 47),
            (80, 40), (85, 35),
        )
        t_pct = next((pct for ceiling, pct in temp_tiers if eff_c <= ceiling), 30)
        adj_tiers = ((3, 100), (6, 80), (9, 70), (20, 50), (30, 45), (40, 40))
        a_pct = next((pct for ceiling, pct in adj_tiers if n_cond <= ceiling), 35)
        amp_table = (
            ("14", 15), ("12", 20), ("10", 30), ("8", 40), ("6", 55),
            ("4", 70), ("3", 85), ("2", 95), ("1", 110), ("1/0", 125),
            ("2/0", 145), ("3/0", 165), ("4/0", 195), ("250", 215),
            ("300", 240), ("350", 260), ("400", 285), ("500", 320),
            ("600", 355), ("700", 380), ("750", 400), ("1000", 545),
        )
        factor = t_pct * a_pct
        picked = next(((sz, base_a, u.div_he(base_a * factor, 10000)) for sz, base_a in amp_table if u.div_he(base_a * factor, 10000) >= load_a), None)
        if picked is None:
            return u.inv(tid, "no_awg")
        return {
            "task_id": tid,
            "status": "valid",
            "awg": picked[0],
            "base_ampacity": picked[1],
            "derated_ampacity": picked[2],
            "temp_pct": t_pct,
            "adj_pct": a_pct,
            "effective_c": eff_c,
        }

    def fn_check_nec392(tid, d, u):
        tray_cls = u.str_id(d.get("tray"), 10)
        wt_limits = {"8A": 800, "12A": 1200, "20A": 2000, "8C": 800, "12C": 1200, "20C": 2000}
        if tray_cls not in wt_limits:
            return u.inv(tid, "bad_tray")
        w_in = u.int_in(d.get("width_in"), 4, 36)
        if w_in is None:
            return u.inv(tid, "bad_width")
        single_layer = d.get("single")
        if type(single_layer) is not bool:
            return u.inv(tid, "bad_single")
        ods, counts, wts = d.get("ods"), d.get("counts"), d.get("wts")
        if not (type(ods) is list and type(counts) is list and type(wts) is list):
            return u.inv(tid, "bad_list")
        if not (1 <= len(ods) <= 20) or len(counts) != len(ods) or len(wts) != len(ods):
            return u.inv(tid, "bad_len")
        items = []
        for raw_od, raw_ct, raw_wt in zip(ods, counts, wts):
            od = u.int_in(raw_od, 100, 5000)
            ct = u.int_in(raw_ct, 1, 100)
            wt = u.int_in(raw_wt, 0, 10000)
            if None in (od, ct, wt):
                return u.inv(tid, "bad_item")
            items.append((od, ct, wt))
        sum_od = sum(od * ct for od, ct, _ in items)
        sum_area = sum(ct * u.div_he(od * od * 785, 1000) for od, ct, _ in items)
        sum_wt = sum(ct * wt for _, ct, wt in items)
        ok_dia = (not single_layer) or (sum_od <= w_in * 1000)
        area_cap = w_in * (600000 if single_layer else 500000)
        ok_area = sum_area <= area_cap
        ok_wt = sum_wt <= wt_limits[tray_cls]
        return {
            "task_id": tid,
            "status": "valid",
            "od_sum_mils": sum_od,
            "area_mils2": sum_area,
            "weight_x100": sum_wt,
            "dia_ok": ok_dia,
            "area_ok": ok_area,
            "wt_ok": ok_wt,
            "ok": ok_dia and ok_area and ok_wt,
        }

    def fn_check_nec430(tid, d, u):
        hp_str = u.str_id(d.get("hp"), 10)
        hp_keys = ("1", "1.5", "2", "3", "5", "7.5", "10", "15", "20", "25", "30", "40", "50", "60", "75", "100", "125", "150", "200")
        if hp_str not in hp_keys:
            return u.inv(tid, "bad_hp")
        volts = u.int_in(d.get("voltage"), 100, 700)
        if volts is None:
            return u.inv(tid, "bad_volt")
        ph = u.int_in(d.get("phase"), 1, 3)
        if ph not in (1, 3):
            return u.inv(tid, "bad_phase")
        code_ltr = u.str_id(d.get("code_letter"), 4)
        if code_ltr not in frozenset("ABCDEFGHJKLMNPRSTUV"):
            return u.inv(tid, "bad_code")
        pos = hp_keys.index(hp_str)
        flc_map = {
            (1, 115): (160, 200, 240, 340, 560, 800, 1000),
            (1, 230): (80, 120, 160, 200, 280, 400, 500),
            (3, 200): (42, 56, 75, 106, 175, 253, 322, 483, 621, 782, 924, 1200, 1500, 1770, 2210, 2850, 3590, 4140, 5520),
            (3, 208): (40, 54, 72, 102, 168, 242, 308, 462, 594, 748, 880, 1140, 1430, 1690, 2110, 2730, 3430, 3960, 5280),
            (3, 230): (36, 48, 65, 92, 152, 215, 280, 420, 540, 680, 800, 1040, 1300, 1540, 1920, 2480, 3120, 3600, 4800),
            (3, 460): (18, 24, 32, 46, 76, 107, 140, 210, 270, 340, 400, 520, 650, 770, 960, 1240, 1560, 1800, 2400),
            (3, 575): (14, 19, 26, 37, 61, 86, 110, 170, 220, 270, 320, 410, 520, 620, 770, 990, 1250, 1440, 1920),
        }
        row = flc_map.get((ph, volts))
        if row is None or pos >= len(row):
            return u.inv(tid, "no_flc")
        flc_x10 = row[pos]
        min_wire = u.div_he(flc_x10 * 5, 4)
        ol_pct = 115 if hp_str == "1" else 125
        ol_x10 = u.div_he(flc_x10 * ol_pct, 100)
        ocpd_target = u.div_he(flc_x10 * 5, 2)
        std_ratings = (150, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000, 1100, 1250, 1500, 1750, 2000, 2250, 2500, 3000, 3500, 4000, 4500, 5000, 6000, 7000, 8000, 10000, 12000, 16000, 20000, 25000, 30000, 40000, 50000, 60000)
        ocpd_x10 = next((r for r in std_ratings if r >= ocpd_target), None)
        if ocpd_x10 is None:
            return u.inv(tid, "no_ocpd")
        wire_table = (
            ("14", 150), ("12", 200), ("10", 300), ("8", 400), ("6", 550),
            ("4", 700), ("3", 850), ("2", 950), ("1", 1100), ("1/0", 1250),
            ("2/0", 1450), ("3/0", 1650), ("4/0", 1950), ("250", 2150),
            ("300", 2400), ("350", 2600), ("400", 2850), ("500", 3200),
            ("600", 3550), ("750", 4000), ("1000", 4750),
        )
        wire_sz = next((sz for sz, cap in wire_table if cap >= min_wire), None)
        if wire_sz is None:
            return u.inv(tid, "no_awg")
        return {
            "task_id": tid,
            "status": "valid",
            "flc_x10": flc_x10,
            "wire_x10": min_wire,
            "overload_x10": ol_x10,
            "ocpd_a": ocpd_x10 // 10,
            "awg": wire_sz,
            "overload_pct": ol_pct,
        }

    def fn_check_nec450(tid, d, u):
        kva = u.int_in(d.get("kva"), 1, 100000)
        if kva is None:
            return u.inv(tid, "bad_kva")
        pri_v = u.int_in(d.get("primary_v"), 120, 69000)
        if pri_v is None:
            return u.inv(tid, "bad_pv")
        sec_v = u.int_in(d.get("secondary_v"), 120, 69000)
        if sec_v is None:
            return u.inv(tid, "bad_sv")
        ph = u.int_in(d.get("phase"), 1, 3)
        if ph not in (1, 3):
            return u.inv(tid, "bad_phase")
        num_scale = 10000 if ph == 1 else 10000000
        den_scale = 1 if ph == 1 else 1732
        pri_fla = u.div_he(kva * num_scale, pri_v * den_scale)
        sec_fla = u.div_he(kva * num_scale, sec_v * den_scale)
        pri_pct = 300 if pri_fla < 20 else (167 if pri_fla < 90 else 125)
        sec_pct = 125 if sec_fla >= 90 else 167
        std_breakers = (150, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000, 1100, 1250, 1500, 1750, 2000, 2250, 2500, 3000, 3500, 4000, 4500, 5000, 6000, 7000, 8000, 10000, 12000, 16000, 20000, 25000, 30000, 40000, 50000, 60000)
        pri_need = u.div_he(pri_fla * pri_pct, 100)
        sec_need = u.div_he(sec_fla * sec_pct, 100)
        pri_ocpd = next((r for r in std_breakers if r >= pri_need), None)
        sec_ocpd = next((r for r in std_breakers if r >= sec_need), None)
        if pri_ocpd is None or sec_ocpd is None:
            return u.inv(tid, "no_ocpd")
        return {
            "task_id": tid,
            "status": "valid",
            "primary_fla_x10": pri_fla,
            "secondary_fla_x10": sec_fla,
            "primary_ocpd_a": pri_ocpd // 10,
            "secondary_ocpd_a": sec_ocpd // 10,
            "primary_pct": pri_pct,
            "secondary_pct": sec_pct,
            "primary_250_x10": u.div_he(pri_fla * 5, 2),
        }

    CHECK_FNS = {
        "mfg-nec3005-trench-cover-depth": fn_check_nec3005,
        "mfg-nec310-ampacity-derate-calc": fn_check_nec310,
        "mfg-nec392-cable-tray-fill-wt": fn_check_nec392,
        "mfg-nec430-motor-branch-ocpd": fn_check_nec430,
        "mfg-nec450-transformer-ocpd-kva": fn_check_nec450,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_nec500(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = []
        for k in ("hazard_class", "seal_distance_in", "nema_rating", "conduits_sealed", "conduits_required", "bonding_ok"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        hc = u.str_id(d["hazard_class"])
        if hc not in ("class1_div1", "class1_div2", "class2_div1", "class2_div2"):
            return u.inv(tid, "bad_hazard_class")
        sd = u.int_in(d["seal_distance_in"], 0, 120)
        if sd is None:
            return u.inv(tid, "bad_seal_distance_in")
        nr = u.str_id(d["nema_rating"])
        if nr not in ("nema_7", "nema_9"):
            return u.inv(tid, "bad_nema_rating")
        cs = u.int_in(d["conduits_sealed"], 0, 200)
        if cs is None:
            return u.inv(tid, "bad_conduits_sealed")
        cr = u.int_in(d["conduits_required"], 1, 200)
        if cr is None:
            return u.inv(tid, "bad_conduits_required")
        bo = u.int_in(d["bonding_ok"], 0, 1)
        if bo is None:
            return u.inv(tid, "bad_bonding_ok")
        ok = sd <= 18 and cs >= cr and bo == 1 and ((hc.startswith("class1") and nr == "nema_7") or (hc.startswith("class2") and nr == "nema_9"))
        if not ok:
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    def fn_check_nec590(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("receptacles", "gfci_receptacles", "cord_ampacity_a", "load_a", "vdrop_pct_x100", "support_ok")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        vals = (
            u.int_in(d["receptacles"], 1, 500),
            u.int_in(d["gfci_receptacles"], 0, 500),
            u.int_in(d["cord_ampacity_a"], 1, 400),
            u.int_in(d["load_a"], 0, 400),
            u.int_in(d["vdrop_pct_x100"], 0, 5000),
            u.int_in(d["support_ok"], 0, 1),
        )
        names = ("receptacles", "gfci_receptacles", "cord_ampacity_a", "load_a", "vdrop_pct_x100", "support_ok")
        for n, v in zip(names, vals):
            if v is None:
                return u.inv(tid, "bad_" + n)
        if vals[1] != vals[0] or vals[3] > vals[2] or vals[4] > 500 or vals[5] != 1:
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    def fn_check_nec625(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("num_chargers", "charger_amps", "breaker_amps", "service_amps", "existing_load_amps", "alms_cap_amps")
        missing = [k for k in names if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        nc = u.int_in(d["num_chargers"], 1, 100)
        ca = u.int_in(d["charger_amps"], 1, 400)
        ba = u.int_in(d["breaker_amps"], 1, 400)
        sa = u.int_in(d["service_amps"], 1, 4000)
        el = u.int_in(d["existing_load_amps"], 0, 4000)
        ac = u.int_in(d["alms_cap_amps"], 0, 4000)
        for n, v in zip(names, (nc, ca, ba, sa, el, ac)):
            if v is None:
                return u.inv(tid, "bad_" + n)
        if ba * 4 < ca * 5 or ac > nc * ca or el + ac > sa:
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    def fn_check_nec690(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("panels", "voc_x10", "vmax_x10", "isc_x10", "cond_a", "ocpd_a", "bus_a", "main_a", "pv_a", "rsd_s")
        missing = [k for k in names if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        limits = ((1, 100), (1, 100000), (1, 100000), (1, 100000), (1, 4000), (1, 4000), (1, 4000), (1, 4000), (1, 4000), (0, 1000))
        got = {}
        for n, (lo, hi) in zip(names, limits):
            v = u.int_in(d[n], lo, hi)
            if v is None:
                return u.inv(tid, "bad_" + n)
            got[n] = v
        if got["panels"] * got["voc_x10"] > got["vmax_x10"]:
            return u.inv(tid, "constraint_failed")
        if got["cond_a"] * 1000 < got["isc_x10"] * 156 or got["ocpd_a"] * 1000 < got["isc_x10"] * 156:
            return u.inv(tid, "constraint_failed")
        if (got["main_a"] + got["pv_a"]) * 100 > got["bus_a"] * 120 or got["rsd_s"] > 30:
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    def fn_check_nfpa13(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("heads", "k_x10", "p_x100", "req_q_x10", "hazen_loss_x100", "elev_loss_x100", "supply_x100", "resid_x100")
        missing = [k for k in names if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        limits = ((1, 100), (10, 1000), (1, 100000), (1, 1000000), (0, 100000), (0, 100000), (1, 100000), (0, 100000))
        g = {}
        for n, (lo, hi) in zip(names, limits):
            v = u.int_in(d[n], lo, hi)
            if v is None:
                return u.inv(tid, "bad_" + n)
            g[n] = v
        if g["k_x10"] * g["k_x10"] * g["p_x100"] < 100 * g["req_q_x10"] * g["req_q_x10"]:
            return u.inv(tid, "constraint_failed")
        if g["supply_x100"] < g["hazen_loss_x100"] + g["elev_loss_x100"] + g["resid_x100"]:
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    CHECK_FNS = {
        "mfg-nec500-class1-div12-bom-qa": fn_check_nec500,
        "mfg-nec590-temp-jobsite-power": fn_check_nec590,
        "mfg-nec625-evse-load-mgmt-calc": fn_check_nec625,
        "mfg-nec690-pv-rapid-shutdown-qa": fn_check_nec690,
        "mfg-nfpa13-sprinkler-kfactor-qa": fn_check_nfpa13,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_nfpa54(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_fields = []
        for key in ("btu_per_hr", "room_volume_cuft"):
            if key not in d or d.get(key) is None:
                need_fields.append(key)
        if need_fields:
            return u.need(tid, need_fields)
        input_btu = u.int_in(d.get("btu_per_hr"), 1, 10000000)
        input_vol = u.int_in(d.get("room_volume_cuft"), 1, 100000000)
        if input_btu is None or input_vol is None:
            return u.inv(tid, "bad_field")
        req_vol = u.div_he(input_btu * 50, 1000)
        ok_vol = (input_vol * 1000) >= (input_btu * 50)
        a1000 = u.div_he(input_btu, 1000)
        a2000 = u.div_he(input_btu, 2000)
        a4000 = u.div_he(input_btu, 4000)
        out = {}
        out["task_id"] = tid
        out["status"] = "valid"
        out["required_volume_cuft"] = req_vol
        out["volume_ok"] = ok_vol
        out["indoor_louver_sqin_1000"] = a1000
        out["outdoor_louver_sqin_2000"] = a2000
        out["outdoor_louver_sqin_4000"] = a4000
        return out

    def fn_check_nfpa72(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for key in ("supervisory_ma", "alarm_ma", "alarm_minutes", "supply_voltage_mv", "wire_resistance_ohm"):
            if key not in d or d.get(key) is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        sup = u.int_in(d.get("supervisory_ma"), 0, 100000)
        alarm = u.int_in(d.get("alarm_ma"), 0, 100000)
        minutes = u.int_in(d.get("alarm_minutes"), 1, 60)
        supply = u.int_in(d.get("supply_voltage_mv"), 16000, 60000)
        res = u.int_in(d.get("wire_resistance_ohm"), 0, 100000)
        if sup is None or alarm is None or minutes is None or supply is None or res is None:
            return u.inv(tid, "bad_field")
        if minutes not in (5, 15):
            return u.inv(tid, "bad_field")
        base = sup * 1440 + alarm * minutes
        total_mah = u.div_he(base * 6, 300)
        total_ah = u.div_he(base * 6, 300000)
        voltage = supply - alarm * res
        return {
            "task_id": tid,
            "status": "valid",
            "battery_mah": total_mah,
            "battery_ah": total_ah,
            "eol_voltage_mv": voltage,
            "voltage_ok": voltage >= 16000,
        }

    def fn_check_nfpa780(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for key in ("perimeter_ft", "perimeter_terminals", "ridge_ft", "ridge_terminals", "down_conductors", "ground_bonded"):
            if key not in d or d.get(key) is None:
                need.append(key)
        if need:
            return u.need(tid, need)
        perim = u.int_in(d.get("perimeter_ft"), 1, 1000000)
        pterm = u.int_in(d.get("perimeter_terminals"), 1, 100000)
        ridge = u.int_in(d.get("ridge_ft"), 0, 1000000)
        rterm = u.int_in(d.get("ridge_terminals"), 1, 100000)
        down = u.int_in(d.get("down_conductors"), 1, 100000)
        ground = d.get("ground_bonded")
        if perim is None or pterm is None or ridge is None or rterm is None or down is None:
            return u.inv(tid, "bad_field")
        if type(ground) is not bool:
            return u.inv(tid, "bad_field")
        perimeter_ok = perim <= (20 * pterm)
        ridge_ok = ridge <= (25 * rterm)
        down_count_ok = down >= 2
        down_spacing_ok = perim <= (100 * down)
        ground_ok = ground is True
        overall = perimeter_ok and ridge_ok and down_count_ok and down_spacing_ok and ground_ok
        return {
            "task_id": tid,
            "status": "valid",
            "perimeter_spacing_ft": u.div_he(perim, pterm),
            "ridge_spacing_ft": u.div_he(ridge, rterm),
            "down_spacing_ft": u.div_he(perim, down),
            "perimeter_ok": perimeter_ok,
            "ridge_ok": ridge_ok,
            "down_count_ok": down_count_ok,
            "down_spacing_ok": down_spacing_ok,
            "ground_bonded_ok": ground_ok,
            "overall_ok": overall,
        }

    def fn_check_iecc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("climate_zone") is None:
            return u.need(tid, ["climate_zone"])
        zone = u.int_in(d.get("climate_zone"), 1, 8)
        if zone is None:
            return u.inv(tid, "bad_field")
        jkey = "fenestration"
        ckey = "fenestration_csv"
        jval = d.get(jkey)
        cval = d.get(ckey)
        if jval is None and cval is None:
            return u.need(tid, [jkey])
        rows = []
        if jval is not None:
            if not isinstance(jval, (list, tuple)) or len(jval) < 1 or len(jval) > 50:
                return u.inv(tid, "bad_fenestration")
            for item in jval:
                if not isinstance(item, (list, tuple)) or len(item) != 3:
                    return u.inv(tid, "bad_fenestration")
                a = u.int_in(item[0], 1, 1000000)
                um = u.int_in(item[1], 1, 2000)
                sm = u.int_in(item[2], 0, 1000)
                if a is None or um is None or sm is None:
                    return u.inv(tid, "bad_fenestration")
                rows.append((a, um, sm))
        else:
            if not isinstance(cval, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(cval, ("area_sqft", "u_milli", "shgc_milli"), 50)
            if parsed is None or len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "bad_csv")
            for item in parsed:
                if not isinstance(item, (list, tuple)) or len(item) != 3:
                    return u.inv(tid, "bad_csv")
                a = u.csv_int(item[0], 1, 1000000)
                um = u.csv_int(item[1], 1, 2000)
                sm = u.csv_int(item[2], 0, 1000)
                if a is None or um is None or sm is None:
                    return u.inv(tid, "bad_csv")
                rows.append((a, um, sm))
            if len(rows) < 1:
                return u.inv(tid, "bad_csv")
        total_area = sum(r[0] for r in rows)
        if total_area <= 0:
            return u.inv(tid, "bad_fenestration")
        sum_u = sum(r[0] * r[1] for r in rows)
        sum_s = sum(r[0] * r[2] for r in rows)
        u_table = {1: 1200, 2: 1200, 3: 1200, 4: 350, 5: 320, 6: 320, 7: 320, 8: 320}
        s_table = {1: 250, 2: 250, 3: 250, 4: 400, 5: 400, 6: 400, 7: 400, 8: 400}
        wu = u.div_he(sum_u, total_area)
        ws = u.div_he(sum_s, total_area)
        ul = u_table[zone]
        sl = s_table[zone]
        uok = wu <= ul
        sok = ws <= sl
        return {
            "task_id": tid,
            "status": "valid",
            "climate_zone": zone,
            "row_count": len(rows),
            "total_area_sqft": total_area,
            "weighted_u_milli": wu,
            "weighted_shgc_milli": ws,
            "u_limit_milli": ul,
            "shgc_limit_milli": sl,
            "u_ok": uok,
            "shgc_ok": sok,
            "overall_ok": uok and sok,
        }

    def fn_check_ocip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("credit_rate_bps") is None:
            return u.need(tid, ["credit_rate_bps"])
        bps = u.int_in(d.get("credit_rate_bps"), 0, 10000)
        if bps is None:
            return u.inv(tid, "bad_field")
        jkey = "payroll"
        ckey = "payroll_csv"
        jval = d.get(jkey)
        cval = d.get(ckey)
        if jval is None and cval is None:
            return u.need(tid, [jkey])
        rows = []
        if jval is not None:
            if not isinstance(jval, (list, tuple)) or len(jval) < 1 or len(jval) > 50:
                return u.inv(tid, "bad_payroll")
            for item in jval:
                if not isinstance(item, (list, tuple)) or len(item) != 5:
                    return u.inv(tid, "bad_payroll")
                if not isinstance(item[0], str):
                    return u.inv(tid, "bad_payroll")
                code = u.str_id(item[0], 20)
                fh = u.int_in(item[1], 0, 1000000)
                fp = u.int_in(item[2], 0, 100000000000)
                ch = u.int_in(item[3], 0, 1000000)
                cp = u.int_in(item[4], 0, 100000000000)
                if code is None or fh is None or fp is None or ch is None or cp is None:
                    return u.inv(tid, "bad_payroll")
                rows.append((code, fh, fp, ch, cp))
        else:
            if not isinstance(cval, str):
                return u.inv(tid, "bad_csv")
            header = ("class_code", "field_hours", "field_payroll_cents", "certified_hours", "certified_payroll_cents")
            parsed = u.parse_csv(cval, header, 50)
            if parsed is None or len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "bad_csv")
            for item in parsed:
                if not isinstance(item, (list, tuple)) or len(item) != 5:
                    return u.inv(tid, "bad_csv")
                if not isinstance(item[0], str):
                    return u.inv(tid, "bad_csv")
                code = u.str_id(item[0], 20)
                fh = u.csv_int(item[1], 0, 1000000)
                fp = u.csv_int(item[2], 0, 100000000000)
                ch = u.csv_int(item[3], 0, 1000000)
                cp = u.csv_int(item[4], 0, 100000000000)
                if code is None or fh is None or fp is None or ch is None or cp is None:
                    return u.inv(tid, "bad_csv")
                rows.append((code, fh, fp, ch, cp))
            if len(rows) < 1:
                return u.inv(tid, "bad_csv")
        agg = {}
        for item in rows:
            code = item[0]
            vals = item[1:]
            if code not in agg:
                agg[code] = [vals[0], vals[1], vals[2], vals[3]]
            else:
                bucket = agg[code]
                bucket[0] += vals[0]
                bucket[1] += vals[1]
                bucket[2] += vals[2]
                bucket[3] += vals[3]
        mismatch = 0
        totals = [0, 0, 0, 0]
        for code in sorted(agg.keys()):
            vals = agg[code]
            if vals[0] != vals[2] or vals[1] != vals[3]:
                mismatch += 1
            totals[0] += vals[0]
            totals[1] += vals[1]
            totals[2] += vals[2]
            totals[3] += vals[3]
        return {
            "task_id": tid,
            "status": "valid",
            "class_count": len(agg),
            "mismatched_classes": mismatch,
            "field_hours": totals[0],
            "field_payroll_cents": totals[1],
            "certified_hours": totals[2],
            "certified_payroll_cents": totals[3],
            "reconciled": mismatch == 0,
            "credit_cents": u.div_he(totals[3] * bps, 10000),
        }

    CHECK_FNS = {
        "mfg-nfpa54-combustion-air-free": fn_check_nfpa54,
        "mfg-nfpa72-nac-vdrop-battery-ah": fn_check_nfpa72,
        "mfg-nfpa780-lightning-prot-qa": fn_check_nfpa780,
        "mfg-nfrc-window-iecc-envelope": fn_check_iecc,
        "mfg-ocip-ccip-wrap-payroll-tie": fn_check_ocip,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_ppi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("base_bid_cents", "unbought_cents", "index_base", "index_current", "deadband_bps")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        b = u.int_in(d.get("base_bid_cents"), 0, 10**14)
        x = u.int_in(d.get("unbought_cents"), 0, 10**14)
        i0 = u.int_in(d.get("index_base"), 1, 10**9)
        i1 = u.int_in(d.get("index_current"), 0, 10**9)
        bd = u.int_in(d.get("deadband_bps"), 0, 10000)
        if b is None or x is None or i0 is None or i1 is None or bd is None or x > b:
            return u.inv(tid, "bad_input")
        chg = u.div_he((i1 - i0) * 10000, i0)
        extra = chg - bd if chg > bd else 0
        amt = u.div_he(x * extra, 10000) if extra > 0 else 0
        return {"task_id": tid, "status": "valid", "delta_bps": chg, "excess_bps": extra, "claim_cents": amt, "triggered": extra > 0}

    def fn_check_precon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("demo_date", "photos") if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        demo = u.parse_date(d.get("demo_date"))
        arr = d.get("photos")
        if demo is None or not isinstance(arr, list) or len(arr) == 0 or len(arr) > 100:
            return u.inv(tid, "bad_input")
        bad = 0
        for row in arr:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            if u.str_id(row.get("parcel_id"), cap=80) is None:
                return u.inv(tid, "bad_input")
            la = u.int_in(row.get("lat_e6"), -90000000, 90000000)
            lo = u.int_in(row.get("lon_e6"), -180000000, 180000000)
            gm = u.int_in(row.get("gauge_mm_x10"), 1, 100000)
            cd = u.parse_date(row.get("captured_date"))
            wg = row.get("witness_signed")
            if la is None or lo is None or gm is None or cd is None or not isinstance(wg, bool):
                return u.inv(tid, "bad_input")
            if cd > demo or (la == 0 and lo == 0) or not wg:
                bad += 1
        return {"task_id": tid, "status": "valid", "photo_count": len(arr), "issue_count": bad, "complete": bad == 0}

    def fn_check_proctor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("mdd_kg_m3", "opt_moisture_bp", "min_compaction_bp") if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        mdd = u.int_in(d.get("mdd_kg_m3"), 500, 5000)
        opt = u.int_in(d.get("opt_moisture_bp"), 0, 100000)
        mc = u.int_in(d.get("min_compaction_bp"), 1, 20000)
        if mdd is None or opt is None or mc is None:
            return u.inv(tid, "bad_input")
        has_j = d.get("samples") is not None
        has_c = d.get("samples_csv") is not None
        if has_j and has_c:
            return u.inv(tid, "bad_input")
        if not has_j and not has_c:
            return u.need(tid, ["samples"])
        data = []
        if has_j:
            raw = d.get("samples")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_input")
            for row in raw:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                x = u.int_in(row[0], 500, 5000)
                y = u.int_in(row[1], 0, 100000)
                if x is None or y is None:
                    return u.inv(tid, "bad_input")
                data.append((x, y))
        else:
            raw = d.get("samples_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("dry_density_kg_m3", "moisture_bp"), max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                x = u.csv_int(row[0], 500, 5000)
                y = u.csv_int(row[1], 0, 100000)
                if x is None or y is None:
                    return u.inv(tid, "bad_input")
                data.append((x, y))
        fails = 0
        lo = None
        hi = 0
        for x, y in data:
            cp = u.div_he(x * 10000, mdd)
            df = y - opt
            ab = -df if df < 0 else df
            if cp < mc or ab > 200:
                fails += 1
            if lo is None or cp < lo:
                lo = cp
            if ab > hi:
                hi = ab
        return {"task_id": tid, "status": "valid", "row_count": len(data), "pass": fails == 0, "fail_count": fails, "min_compaction_bp": lo, "max_abs_moisture_delta_bp": hi}

    def fn_check_pex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("room_area_sqft", "heat_load_btu", "spacing_in", "delta_t_f", "max_loop_ft")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        a = u.int_in(d.get("room_area_sqft"), 1, 10**9)
        h = u.int_in(d.get("heat_load_btu"), 0, 10**12)
        s = u.int_in(d.get("spacing_in"), 1, 48)
        dt = u.int_in(d.get("delta_t_f"), 1, 100)
        lim = u.int_in(d.get("max_loop_ft"), 1, 300)
        if a is None or h is None or s is None or dt is None or lim is None:
            return u.inv(tid, "bad_input")
        total = (a * 12 + s - 1) // s
        n = (total + lim - 1) // lim
        each = (total + n - 1) // n
        if each > lim or each > 300:
            return u.inv(tid, "bad_input")
        mg = u.div_he(h * 2, dt)
        per = u.div_he(mg, n)
        return {"task_id": tid, "status": "valid", "loops": n, "total_pipe_ft": total, "loop_length_ft": each, "gpm_milli_per_loop": per, "total_ports": n * 2}

    def fn_check_rebar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("bars") is None:
            return u.need(tid, ["bars"])
        rows = d.get("bars")
        if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        unit = {3: 376, 4: 668, 5: 1043, 6: 1502, 7: 2044, 8: 2670, 9: 3400, 10: 4303, 11: 5313}
        tlen = 0
        tw = 0
        tc = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            sz = u.int_in(row.get("size"), 3, 11)
            ln = u.int_in(row.get("length_in"), 1, 10**7)
            ct = u.int_in(row.get("count"), 1, 10**6)
            h9 = u.int_in(row.get("hooks90"), 0, 1000)
            h18 = u.int_in(row.get("hooks180"), 0, 1000)
            sp = u.int_in(row.get("splices"), 0, 1000)
            if sz is None or ln is None or ct is None or h9 is None or h18 is None or sp is None:
                return u.inv(tid, "bad_input")
            db = sz * 125
            lm = ln * 1000 + h9 * 12 * db + h18 * 4 * db + sp * 40 * db
            tlen += lm * ct
            tw += u.div_he(lm * unit[sz] * ct, 12000)
            tc += ct
        return {"task_id": tid, "status": "valid", "placements": len(rows), "bar_count": tc, "total_length_ft_milli": u.div_he(tlen, 12), "weight_milli_lb": tw, "milli_tons": u.div_he(tw, 2000)}

    CHECK_FNS = {
        "mfg-ppi-enr-escalation-adjust": fn_check_ppi,
        "mfg-precon-crack-survey-index": fn_check_precon,
        "mfg-proctor-nuclear-density-qa": fn_check_proctor,
        "mfg-radiant-pex-loop-manifold": fn_check_pex,
        "mfg-rebar-bar-schedule-tonnage": fn_check_rebar,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Underground wiring methods + surface cover types to NEC 300.5 burial depth QA": "mfg-nec3005-trench-cover-depth",
  "Circuit amps, ambient C, rooftop offset & bundle count to NEC 310.16 AWG": "mfg-nec310-ampacity-derate-calc",
  "Tray cable ODs, lb/ft & counts to NEC 392 cross-sectional fill & rung load": "mfg-nec392-cable-tray-fill-wt",
  "Motor HP, voltage, phase & code letter to NEC 430 FLC, conductor & breaker": "mfg-nec430-motor-branch-ocpd",
  "Three-phase/single-phase transformer kVA & V to NEC 450.3 primary/sec OCPD": "mfg-nec450-transformer-ocpd-kva",
  "Hazardous location (Class I/II Div 1/2) wiring BOM to EYS seal & IS barrier QA": "mfg-nec500-class1-div12-bom-qa",
  "Jobsite temporary power spider-boxes, cord runs & tools to NEC 590 GFCI audit": "mfg-nec590-temp-jobsite-power",
  "EV charger bank counts + site service headroom to NEC 625.42 EMS amp limits": "mfg-nec625-evse-load-mgmt-calc",
  "Rooftop solar PV string specs + inverter ratings to NEC 690.7/690.8/690.12 QA": "mfg-nec690-pv-rapid-shutdown-qa",
  "Fire sprinkler branch layout + K-factor & hazard density to residual PSI check": "mfg-nfpa13-sprinkler-kfactor-qa",
  "Furnace/boiler BTU inputs + room volume to NFPA 54 combustion-air louver area": "mfg-nfpa54-combustion-air-free",
  "Fire alarm horn/strobe circuit + FACP specs to NFPA 72 battery Ah & V-drop": "mfg-nfpa72-nac-vdrop-battery-ah",
  "Roof parapet geometry & down-conductor spacing to NFPA 780 rolling-sphere QA": "mfg-nfpa780-lightning-prot-qa",
  "Window/door schedule NFRC U-factor & SHGC CSV to IECC climate-zone audit": "mfg-nfrc-window-iecc-envelope",
  "Wrap-up OCIP/CCIP monthly sub payroll CSV to GL/WC insurance credit tie-out": "mfg-ocip-ccip-wrap-payroll-tie",
  "Base-bid material contracts + BLS PPI/ENR index series to escalation claim": "mfg-ppi-enr-escalation-adjust",
  "Pre-construction adjacent-building photo & crack-gauge log to completeness QA": "mfg-precon-crack-survey-index",
  "Field nuclear-gauge density & moisture CSV vs lab Proctor to compaction QA": "mfg-proctor-nuclear-density-qa",
  "Room heating loads + PEX spacing to balanced <=300-ft loops & manifold ports": "mfg-radiant-pex-loop-manifold",
  "Rebar placement list (#3-#11 bars, hooks, lap splices) to CRSI tonnage takeoff": "mfg-rebar-bar-schedule-tonnage"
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
