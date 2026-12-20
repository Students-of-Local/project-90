#!/usr/bin/env python3
"""Deterministic renderer for mfg-nec3005-trench-cover-depth."""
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
    def fn_render_nec3005(tid, d, u):
        w = u.str_id(d.get("wiring"), 20)
        if w not in ("rmc", "pvc", "direct"):
            return u.inv(tid, "bad_wiring")
        s = u.str_id(d.get("surface"), 20)
        if s not in ("normal", "driveway", "highway", "slab"):
            return u.inv(tid, "bad_surface")
        g = d.get("gfci")
        if type(g) is not bool:
            return u.inv(tid, "bad_gfci")
        cov = u.int_in(d.get("cover_in"), 0, 120)
        if cov is None:
            return u.inv(tid, "bad_cover")
        m = {"rmc": 6, "pvc": 18, "direct": 24}[w]
        if s == "highway" and m < 24:
            m = 24
        elif s == "slab" and m < 12:
            m = 12
        elif s == "driveway" and w == "direct":
            m = 12 if g else 18
        if g and w == "direct" and s == "normal" and m > 12:
            m = 12
        return {"task_id": tid, "status": "valid", "min_cover_in": m, "adequate": cov >= m, "margin_in": cov - m}

    def fn_render_nec310(tid, d, u):
        amps = u.int_in(d.get("amps"), 1, 2000)
        if amps is None:
            return u.inv(tid, "bad_amps")
        amb = u.int_in(d.get("ambient_c"), -20, 80)
        if amb is None:
            return u.inv(tid, "bad_amb")
        roof = d.get("rooftop")
        if type(roof) is not bool:
            return u.inv(tid, "bad_roof")
        cond = u.int_in(d.get("conductors"), 1, 100)
        if cond is None:
            return u.inv(tid, "bad_cond")
        eff = amb + (33 if roof else 0)
        if eff <= 30:
            tp = 100
        elif eff <= 35:
            tp = 94
        elif eff <= 40:
            tp = 88
        elif eff <= 45:
            tp = 82
        elif eff <= 50:
            tp = 75
        elif eff <= 55:
            tp = 67
        elif eff <= 60:
            tp = 61
        elif eff <= 65:
            tp = 58
        elif eff <= 70:
            tp = 50
        elif eff <= 75:
            tp = 47
        elif eff <= 80:
            tp = 40
        elif eff <= 85:
            tp = 35
        else:
            tp = 30
        if cond <= 3:
            ap = 100
        elif cond <= 6:
            ap = 80
        elif cond <= 9:
            ap = 70
        elif cond <= 20:
            ap = 50
        elif cond <= 30:
            ap = 45
        elif cond <= 40:
            ap = 40
        else:
            ap = 35
        tbl = [("14", 15), ("12", 20), ("10", 30), ("8", 40), ("6", 55), ("4", 70), ("3", 85), ("2", 95), ("1", 110), ("1/0", 125), ("2/0", 145), ("3/0", 165), ("4/0", 195), ("250", 215), ("300", 240), ("350", 260), ("400", 285), ("500", 320), ("600", 355), ("700", 380), ("750", 400), ("1000", 545)]
        awg = None
        base = 0
        der = 0
        for a, b in tbl:
            x = u.div_he(b * tp * ap, 10000)
            if x >= amps:
                awg = a
                base = b
                der = x
                break
        if awg is None:
            return u.inv(tid, "no_awg")
        return {"task_id": tid, "status": "valid", "awg": awg, "base_ampacity": base, "derated_ampacity": der, "temp_pct": tp, "adj_pct": ap, "effective_c": eff}

    def fn_render_nec392(tid, d, u):
        tray = u.str_id(d.get("tray"), 10)
        caps = {"8A": 800, "12A": 1200, "20A": 2000, "8C": 800, "12C": 1200, "20C": 2000}
        if tray not in caps:
            return u.inv(tid, "bad_tray")
        width = u.int_in(d.get("width_in"), 4, 36)
        if width is None:
            return u.inv(tid, "bad_width")
        single = d.get("single")
        if type(single) is not bool:
            return u.inv(tid, "bad_single")
        ods = d.get("ods")
        counts = d.get("counts")
        wts = d.get("wts")
        if type(ods) is not list or type(counts) is not list or type(wts) is not list:
            return u.inv(tid, "bad_list")
        n = len(ods)
        if n < 1 or n > 20 or len(counts) != n or len(wts) != n:
            return u.inv(tid, "bad_len")
        od_sum = 0
        area = 0
        total_wt = 0
        for i in range(n):
            od = u.int_in(ods[i], 100, 5000)
            ct = u.int_in(counts[i], 1, 100)
            wt = u.int_in(wts[i], 0, 10000)
            if od is None or ct is None or wt is None:
                return u.inv(tid, "bad_item")
            od_sum += od * ct
            area += ct * u.div_he(od * od * 785, 1000)
            total_wt += ct * wt
        diam_ok = True if not single else od_sum <= width * 1000
        area_ok = area <= (width * 600000 if single else width * 500000)
        wt_ok = total_wt <= caps[tray]
        return {"task_id": tid, "status": "valid", "od_sum_mils": od_sum, "area_mils2": area, "weight_x100": total_wt, "dia_ok": diam_ok, "area_ok": area_ok, "wt_ok": wt_ok, "ok": diam_ok and area_ok and wt_ok}

    def fn_render_nec430(tid, d, u):
        hp = u.str_id(d.get("hp"), 10)
        hpl = ["1", "1.5", "2", "3", "5", "7.5", "10", "15", "20", "25", "30", "40", "50", "60", "75", "100", "125", "150", "200"]
        if hp not in hpl:
            return u.inv(tid, "bad_hp")
        volt = u.int_in(d.get("voltage"), 100, 700)
        if volt is None:
            return u.inv(tid, "bad_volt")
        phase = u.int_in(d.get("phase"), 1, 3)
        if phase not in (1, 3):
            return u.inv(tid, "bad_phase")
        cl = u.str_id(d.get("code_letter"), 4)
        if cl not in ("A", "B", "C", "D", "E", "F", "G", "H", "J", "K", "L", "M", "N", "P", "R", "S", "T", "U", "V"):
            return u.inv(tid, "bad_code")
        idx = hpl.index(hp)
        if phase == 1:
            if volt == 115:
                vals = [160, 200, 240, 340, 560, 800, 1000]
            elif volt == 230:
                vals = [80, 120, 160, 200, 280, 400, 500]
            else:
                return u.inv(tid, "no_flc")
            if idx >= len(vals):
                return u.inv(tid, "no_flc")
            flc = vals[idx]
        else:
            tbl = {
                200: [42, 56, 75, 106, 175, 253, 322, 483, 621, 782, 924, 1200, 1500, 1770, 2210, 2850, 3590, 4140, 5520],
                208: [40, 54, 72, 102, 168, 242, 308, 462, 594, 748, 880, 1140, 1430, 1690, 2110, 2730, 3430, 3960, 5280],
                230: [36, 48, 65, 92, 152, 215, 280, 420, 540, 680, 800, 1040, 1300, 1540, 1920, 2480, 3120, 3600, 4800],
                460: [18, 24, 32, 46, 76, 107, 140, 210, 270, 340, 400, 520, 650, 770, 960, 1240, 1560, 1800, 2400],
                575: [14, 19, 26, 37, 61, 86, 110, 170, 220, 270, 320, 410, 520, 620, 770, 990, 1250, 1440, 1920],
            }
            if volt not in tbl:
                return u.inv(tid, "no_flc")
            flc = tbl[volt][idx]
        wire = u.div_he(flc * 125, 100)
        opct = 115 if hp == "1" else 125
        overload = u.div_he(flc * opct, 100)
        target = u.div_he(flc * 250, 100)
        std = [150, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000, 1100, 1250, 1500, 1750, 2000, 2250, 2500, 3000, 3500, 4000, 4500, 5000, 6000, 7000, 8000, 10000, 12000, 16000, 20000, 25000, 30000, 40000, 50000, 60000]
        ocpd = None
        for s in std:
            if s >= target:
                ocpd = s
                break
        if ocpd is None:
            return u.inv(tid, "no_ocpd")
        wtbl = [("14", 150), ("12", 200), ("10", 300), ("8", 400), ("6", 550), ("4", 700), ("3", 850), ("2", 950), ("1", 1100), ("1/0", 1250), ("2/0", 1450), ("3/0", 1650), ("4/0", 1950), ("250", 2150), ("300", 2400), ("350", 2600), ("400", 2850), ("500", 3200), ("600", 3550), ("750", 4000), ("1000", 4750)]
        awg = None
        for a, c in wtbl:
            if c >= wire:
                awg = a
                break
        if awg is None:
            return u.inv(tid, "no_awg")
        return {"task_id": tid, "status": "valid", "flc_x10": flc, "wire_x10": wire, "overload_x10": overload, "ocpd_a": ocpd // 10, "awg": awg, "overload_pct": opct}

    def fn_render_nec450(tid, d, u):
        kva = u.int_in(d.get("kva"), 1, 100000)
        if kva is None:
            return u.inv(tid, "bad_kva")
        pv = u.int_in(d.get("primary_v"), 120, 69000)
        if pv is None:
            return u.inv(tid, "bad_pv")
        sv = u.int_in(d.get("secondary_v"), 120, 69000)
        if sv is None:
            return u.inv(tid, "bad_sv")
        phase = u.int_in(d.get("phase"), 1, 3)
        if phase not in (1, 3):
            return u.inv(tid, "bad_phase")
        if phase == 1:
            pfla = u.div_he(kva * 10000, pv)
            sfla = u.div_he(kva * 10000, sv)
        else:
            pfla = u.div_he(kva * 10000000, pv * 1732)
            sfla = u.div_he(kva * 10000000, sv * 1732)
        if pfla < 20:
            ppct = 300
        elif pfla < 90:
            ppct = 167
        else:
            ppct = 125
        spct = 125 if sfla >= 90 else 167
        pt = u.div_he(pfla * ppct, 100)
        st = u.div_he(sfla * spct, 100)
        std = [150, 200, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000, 1100, 1250, 1500, 1750, 2000, 2250, 2500, 3000, 3500, 4000, 4500, 5000, 6000, 7000, 8000, 10000, 12000, 16000, 20000, 25000, 30000, 40000, 50000, 60000]
        pocpd = None
        for s in std:
            if s >= pt:
                pocpd = s
                break
        socpd = None
        for s in std:
            if s >= st:
                socpd = s
                break
        if pocpd is None or socpd is None:
            return u.inv(tid, "no_ocpd")
        p250 = u.div_he(pfla * 250, 100)
        return {"task_id": tid, "status": "valid", "primary_fla_x10": pfla, "secondary_fla_x10": sfla, "primary_ocpd_a": pocpd // 10, "secondary_ocpd_a": socpd // 10, "primary_pct": ppct, "secondary_pct": spct, "primary_250_x10": p250}

    RENDER_FNS = {
        "mfg-nec3005-trench-cover-depth": fn_render_nec3005,
        "mfg-nec310-ampacity-derate-calc": fn_render_nec310,
        "mfg-nec392-cable-tray-fill-wt": fn_render_nec392,
        "mfg-nec430-motor-branch-ocpd": fn_render_nec430,
        "mfg-nec450-transformer-ocpd-kva": fn_render_nec450,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_nec500(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("hazard_class", "seal_distance_in", "nema_rating", "conduits_sealed", "conduits_required", "bonding_ok")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        hc = u.str_id(d["hazard_class"])
        sd = u.int_in(d["seal_distance_in"], 0, 120)
        nr = u.str_id(d["nema_rating"])
        cs = u.int_in(d["conduits_sealed"], 0, 200)
        cr = u.int_in(d["conduits_required"], 1, 200)
        bo = u.int_in(d["bonding_ok"], 0, 1)
        if hc not in ("class1_div1", "class1_div2", "class2_div1", "class2_div2"):
            return u.inv(tid, "bad_hazard_class")
        if sd is None:
            return u.inv(tid, "bad_seal_distance_in")
        if nr not in ("nema_7", "nema_9"):
            return u.inv(tid, "bad_nema_rating")
        if cs is None:
            return u.inv(tid, "bad_conduits_sealed")
        if cr is None:
            return u.inv(tid, "bad_conduits_required")
        if bo is None:
            return u.inv(tid, "bad_bonding_ok")
        if sd > 18 or cs < cr or bo != 1 or (hc.startswith("class1") and nr != "nema_7") or (hc.startswith("class2") and nr != "nema_9"):
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    def fn_render_nec590(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("receptacles", "gfci_receptacles", "cord_ampacity_a", "load_a", "vdrop_pct_x100", "support_ok")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rc = u.int_in(d["receptacles"], 1, 500)
        gf = u.int_in(d["gfci_receptacles"], 0, 500)
        ca = u.int_in(d["cord_ampacity_a"], 1, 400)
        la = u.int_in(d["load_a"], 0, 400)
        vd = u.int_in(d["vdrop_pct_x100"], 0, 5000)
        so = u.int_in(d["support_ok"], 0, 1)
        if rc is None: return u.inv(tid, "bad_receptacles")
        if gf is None: return u.inv(tid, "bad_gfci_receptacles")
        if ca is None: return u.inv(tid, "bad_cord_ampacity_a")
        if la is None: return u.inv(tid, "bad_load_a")
        if vd is None: return u.inv(tid, "bad_vdrop_pct_x100")
        if so is None: return u.inv(tid, "bad_support_ok")
        if gf != rc or la > ca or vd > 500 or so != 1:
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    def fn_render_nec625(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("num_chargers", "charger_amps", "breaker_amps", "service_amps", "existing_load_amps", "alms_cap_amps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        nc = u.int_in(d["num_chargers"], 1, 100)
        ca = u.int_in(d["charger_amps"], 1, 400)
        ba = u.int_in(d["breaker_amps"], 1, 400)
        sa = u.int_in(d["service_amps"], 1, 4000)
        el = u.int_in(d["existing_load_amps"], 0, 4000)
        ac = u.int_in(d["alms_cap_amps"], 0, 4000)
        if nc is None: return u.inv(tid, "bad_num_chargers")
        if ca is None: return u.inv(tid, "bad_charger_amps")
        if ba is None: return u.inv(tid, "bad_breaker_amps")
        if sa is None: return u.inv(tid, "bad_service_amps")
        if el is None: return u.inv(tid, "bad_existing_load_amps")
        if ac is None: return u.inv(tid, "bad_alms_cap_amps")
        total = nc * ca
        if ba * 4 < ca * 5 or ac > total or el + ac > sa:
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    def fn_render_nec690(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("panels", "voc_x10", "vmax_x10", "isc_x10", "cond_a", "ocpd_a", "bus_a", "main_a", "pv_a", "rsd_s")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pn = u.int_in(d["panels"], 1, 100)
        vo = u.int_in(d["voc_x10"], 1, 100000)
        vm = u.int_in(d["vmax_x10"], 1, 100000)
        isc = u.int_in(d["isc_x10"], 1, 100000)
        co = u.int_in(d["cond_a"], 1, 4000)
        oc = u.int_in(d["ocpd_a"], 1, 4000)
        bu = u.int_in(d["bus_a"], 1, 4000)
        ma = u.int_in(d["main_a"], 1, 4000)
        pv = u.int_in(d["pv_a"], 1, 4000)
        rs = u.int_in(d["rsd_s"], 0, 1000)
        if pn is None: return u.inv(tid, "bad_panels")
        if vo is None: return u.inv(tid, "bad_voc_x10")
        if vm is None: return u.inv(tid, "bad_vmax_x10")
        if isc is None: return u.inv(tid, "bad_isc_x10")
        if co is None: return u.inv(tid, "bad_cond_a")
        if oc is None: return u.inv(tid, "bad_ocpd_a")
        if bu is None: return u.inv(tid, "bad_bus_a")
        if ma is None: return u.inv(tid, "bad_main_a")
        if pv is None: return u.inv(tid, "bad_pv_a")
        if rs is None: return u.inv(tid, "bad_rsd_s")
        if pn * vo > vm or co * 1000 < isc * 156 or oc * 1000 < isc * 156 or (ma + pv) * 100 > bu * 120 or rs > 30:
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    def fn_render_nfpa13(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("heads", "k_x10", "p_x100", "req_q_x10", "hazen_loss_x100", "elev_loss_x100", "supply_x100", "resid_x100")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        hd = u.int_in(d["heads"], 1, 100)
        kk = u.int_in(d["k_x10"], 10, 1000)
        pp = u.int_in(d["p_x100"], 1, 100000)
        rq = u.int_in(d["req_q_x10"], 1, 1000000)
        hz = u.int_in(d["hazen_loss_x100"], 0, 100000)
        ev = u.int_in(d["elev_loss_x100"], 0, 100000)
        su = u.int_in(d["supply_x100"], 1, 100000)
        rs = u.int_in(d["resid_x100"], 0, 100000)
        if hd is None: return u.inv(tid, "bad_heads")
        if kk is None: return u.inv(tid, "bad_k_x10")
        if pp is None: return u.inv(tid, "bad_p_x100")
        if rq is None: return u.inv(tid, "bad_req_q_x10")
        if hz is None: return u.inv(tid, "bad_hazen_loss_x100")
        if ev is None: return u.inv(tid, "bad_elev_loss_x100")
        if su is None: return u.inv(tid, "bad_supply_x100")
        if rs is None: return u.inv(tid, "bad_resid_x100")
        if kk * kk * pp < 100 * rq * rq or su < hz + ev + rs:
            return u.inv(tid, "constraint_failed")
        return {"task_id": tid, "status": "valid", "verified": True}

    RENDER_FNS = {
        "mfg-nec500-class1-div12-bom-qa": fn_render_nec500,
        "mfg-nec590-temp-jobsite-power": fn_render_nec590,
        "mfg-nec625-evse-load-mgmt-calc": fn_render_nec625,
        "mfg-nec690-pv-rapid-shutdown-qa": fn_render_nec690,
        "mfg-nfpa13-sprinkler-kfactor-qa": fn_render_nfpa13,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_nfpa54(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("btu_per_hr", "room_volume_cuft")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        btu = u.int_in(d.get("btu_per_hr"), 1, 10000000)
        if btu is None:
            return u.inv(tid, "bad_field")
        vol = u.int_in(d.get("room_volume_cuft"), 1, 100000000)
        if vol is None:
            return u.inv(tid, "bad_field")
        return {
            "task_id": tid,
            "status": "valid",
            "required_volume_cuft": u.div_he(btu * 50, 1000),
            "volume_ok": vol * 1000 >= btu * 50,
            "indoor_louver_sqin_1000": u.div_he(btu, 1000),
            "outdoor_louver_sqin_2000": u.div_he(btu, 2000),
            "outdoor_louver_sqin_4000": u.div_he(btu, 4000),
        }

    def fn_render_nfpa72(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("supervisory_ma", "alarm_ma", "alarm_minutes", "supply_voltage_mv", "wire_resistance_ohm")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        sup = u.int_in(d.get("supervisory_ma"), 0, 100000)
        alarm = u.int_in(d.get("alarm_ma"), 0, 100000)
        minutes = u.int_in(d.get("alarm_minutes"), 1, 60)
        supply = u.int_in(d.get("supply_voltage_mv"), 16000, 60000)
        res = u.int_in(d.get("wire_resistance_ohm"), 0, 100000)
        if sup is None or alarm is None or minutes is None or supply is None or res is None:
            return u.inv(tid, "bad_field")
        if minutes != 5 and minutes != 15:
            return u.inv(tid, "bad_field")
        mah_sf_num = (sup * 24 * 60 + alarm * minutes) * 6
        eol_mv = supply - alarm * res
        return {
            "task_id": tid,
            "status": "valid",
            "battery_mah": u.div_he(mah_sf_num, 300),
            "battery_ah": u.div_he(mah_sf_num, 300000),
            "eol_voltage_mv": eol_mv,
            "voltage_ok": eol_mv >= 16000,
        }

    def fn_render_nfpa780(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("perimeter_ft", "perimeter_terminals", "ridge_ft", "ridge_terminals", "down_conductors", "ground_bonded")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        perim = u.int_in(d.get("perimeter_ft"), 1, 1000000)
        pterm = u.int_in(d.get("perimeter_terminals"), 1, 100000)
        ridge = u.int_in(d.get("ridge_ft"), 0, 1000000)
        rterm = u.int_in(d.get("ridge_terminals"), 1, 100000)
        down = u.int_in(d.get("down_conductors"), 1, 100000)
        ground = d.get("ground_bonded")
        if perim is None or pterm is None or ridge is None or rterm is None or down is None or not isinstance(ground, bool):
            return u.inv(tid, "bad_field")
        p_ok = perim <= pterm * 20
        r_ok = ridge <= rterm * 25
        dc_ok = down >= 2
        ds_ok = perim <= down * 100
        g_ok = bool(ground)
        return {
            "task_id": tid,
            "status": "valid",
            "perimeter_spacing_ft": u.div_he(perim, pterm),
            "ridge_spacing_ft": u.div_he(ridge, rterm),
            "down_spacing_ft": u.div_he(perim, down),
            "perimeter_ok": p_ok,
            "ridge_ok": r_ok,
            "down_count_ok": dc_ok,
            "down_spacing_ok": ds_ok,
            "ground_bonded_ok": g_ok,
            "overall_ok": p_ok and r_ok and dc_ok and ds_ok and g_ok,
        }

    def fn_render_iecc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "climate_zone" not in d or d.get("climate_zone") is None:
            return u.need(tid, ["climate_zone"])
        zone = u.int_in(d.get("climate_zone"), 1, 8)
        if zone is None:
            return u.inv(tid, "bad_field")
        json_key = "fenestration"
        csv_key = "fenestration_csv"
        has_json = json_key in d and d.get(json_key) is not None
        has_csv = csv_key in d and d.get(csv_key) is not None
        if not has_json and not has_csv:
            return u.need(tid, [json_key])
        rows = []
        if has_json:
            raw_rows = d.get(json_key)
            if not isinstance(raw_rows, (list, tuple)) or len(raw_rows) == 0 or len(raw_rows) > 50:
                return u.inv(tid, "bad_fenestration")
            for row in raw_rows:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_fenestration")
                area = u.int_in(row[0], 1, 1000000)
                u_milli = u.int_in(row[1], 1, 2000)
                shgc_milli = u.int_in(row[2], 0, 1000)
                if area is None or u_milli is None or shgc_milli is None:
                    return u.inv(tid, "bad_fenestration")
                rows.append((area, u_milli, shgc_milli))
        else:
            raw = d.get(csv_key)
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            header = ("area_sqft", "u_milli", "shgc_milli")
            parsed = u.parse_csv(raw, header, 50)
            if parsed is None or len(parsed) == 0 or len(parsed) > 50:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_csv")
                area = u.csv_int(row[0], 1, 1000000)
                u_milli = u.csv_int(row[1], 1, 2000)
                shgc_milli = u.csv_int(row[2], 0, 1000)
                if area is None or u_milli is None or shgc_milli is None:
                    return u.inv(tid, "bad_csv")
                rows.append((area, u_milli, shgc_milli))
            if len(rows) == 0:
                return u.inv(tid, "bad_csv")
        u_limits = {1: 1200, 2: 1200, 3: 1200, 4: 350, 5: 320, 6: 320, 7: 320, 8: 320}
        s_limits = {1: 250, 2: 250, 3: 250, 4: 400, 5: 400, 6: 400, 7: 400, 8: 400}
        total_area = 0
        sum_u = 0
        sum_s = 0
        for area, u_milli, shgc_milli in rows:
            total_area += area
            sum_u += area * u_milli
            sum_s += area * shgc_milli
        if total_area <= 0:
            return u.inv(tid, "bad_fenestration")
        weight_u = u.div_he(sum_u, total_area)
        weight_s = u.div_he(sum_s, total_area)
        u_limit = u_limits[zone]
        s_limit = s_limits[zone]
        u_ok = weight_u <= u_limit
        s_ok = weight_s <= s_limit
        return {
            "task_id": tid,
            "status": "valid",
            "climate_zone": zone,
            "row_count": len(rows),
            "total_area_sqft": total_area,
            "weighted_u_milli": weight_u,
            "weighted_shgc_milli": weight_s,
            "u_limit_milli": u_limit,
            "shgc_limit_milli": s_limit,
            "u_ok": u_ok,
            "shgc_ok": s_ok,
            "overall_ok": u_ok and s_ok,
        }

    def fn_render_ocip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "credit_rate_bps" not in d or d.get("credit_rate_bps") is None:
            return u.need(tid, ["credit_rate_bps"])
        bps = u.int_in(d.get("credit_rate_bps"), 0, 10000)
        if bps is None:
            return u.inv(tid, "bad_field")
        jkey = "payroll"
        ckey = "payroll_csv"
        has_json = jkey in d and d.get(jkey) is not None
        has_csv = ckey in d and d.get(ckey) is not None
        if not has_json and not has_csv:
            return u.need(tid, [jkey])
        rows = []
        if has_json:
            raw_rows = d.get(jkey)
            if not isinstance(raw_rows, (list, tuple)) or len(raw_rows) == 0 or len(raw_rows) > 50:
                return u.inv(tid, "bad_payroll")
            for row in raw_rows:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_payroll")
                if not isinstance(row[0], str):
                    return u.inv(tid, "bad_payroll")
                code = u.str_id(row[0], 20)
                fh = u.int_in(row[1], 0, 1000000)
                fp = u.int_in(row[2], 0, 100000000000)
                ch = u.int_in(row[3], 0, 1000000)
                cp = u.int_in(row[4], 0, 100000000000)
                if code is None or fh is None or fp is None or ch is None or cp is None:
                    return u.inv(tid, "bad_payroll")
                rows.append((code, fh, fp, ch, cp))
        else:
            raw = d.get(ckey)
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            header = ("class_code", "field_hours", "field_payroll_cents", "certified_hours", "certified_payroll_cents")
            parsed = u.parse_csv(raw, header, 50)
            if parsed is None or len(parsed) == 0 or len(parsed) > 50:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                if not isinstance(row[0], str):
                    return u.inv(tid, "bad_csv")
                code = u.str_id(row[0], 20)
                fh = u.csv_int(row[1], 0, 1000000)
                fp = u.csv_int(row[2], 0, 100000000000)
                ch = u.csv_int(row[3], 0, 1000000)
                cp = u.csv_int(row[4], 0, 100000000000)
                if code is None or fh is None or fp is None or ch is None or cp is None:
                    return u.inv(tid, "bad_csv")
                rows.append((code, fh, fp, ch, cp))
            if len(rows) == 0:
                return u.inv(tid, "bad_csv")
        agg = {}
        for code, fh, fp, ch, cp in rows:
            if code in agg:
                cur = agg[code]
                agg[code] = (cur[0] + fh, cur[1] + fp, cur[2] + ch, cur[3] + cp)
            else:
                agg[code] = (fh, fp, ch, cp)
        mismatch = 0
        tot_fh = 0
        tot_fp = 0
        tot_ch = 0
        tot_cp = 0
        for code in sorted(agg.keys()):
            fh, fp, ch, cp = agg[code]
            if fh != ch or fp != cp:
                mismatch += 1
            tot_fh += fh
            tot_fp += fp
            tot_ch += ch
            tot_cp += cp
        return {
            "task_id": tid,
            "status": "valid",
            "class_count": len(agg),
            "mismatched_classes": mismatch,
            "field_hours": tot_fh,
            "field_payroll_cents": tot_fp,
            "certified_hours": tot_ch,
            "certified_payroll_cents": tot_cp,
            "reconciled": mismatch == 0,
            "credit_cents": u.div_he(tot_cp * bps, 10000),
        }

    RENDER_FNS = {
        "mfg-nfpa54-combustion-air-free": fn_render_nfpa54,
        "mfg-nfpa72-nac-vdrop-battery-ah": fn_render_nfpa72,
        "mfg-nfpa780-lightning-prot-qa": fn_render_nfpa780,
        "mfg-nfrc-window-iecc-envelope": fn_render_iecc,
        "mfg-ocip-ccip-wrap-payroll-tie": fn_render_ocip,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_ppi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("base_bid_cents", "unbought_cents", "index_base", "index_current", "deadband_bps")
        miss = [k for k in names if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        base = u.int_in(d.get("base_bid_cents"), 0, 10**14)
        unb = u.int_in(d.get("unbought_cents"), 0, 10**14)
        ib = u.int_in(d.get("index_base"), 1, 10**9)
        ic = u.int_in(d.get("index_current"), 0, 10**9)
        db = u.int_in(d.get("deadband_bps"), 0, 10000)
        if base is None or unb is None or ib is None or ic is None or db is None or unb > base:
            return u.inv(tid, "bad_input")
        delta = u.div_he((ic - ib) * 10000, ib)
        ex = delta - db if delta > db else 0
        claim = u.div_he(unb * ex, 10000) if ex > 0 else 0
        return {"task_id": tid, "status": "valid", "delta_bps": delta, "excess_bps": ex, "claim_cents": claim, "triggered": ex > 0}

    def fn_render_precon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("demo_date", "photos") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        demo = u.parse_date(d.get("demo_date"))
        photos = d.get("photos")
        if demo is None or not isinstance(photos, list) or len(photos) == 0 or len(photos) > 100:
            return u.inv(tid, "bad_input")
        issues = 0
        for p in photos:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_input")
            if u.str_id(p.get("parcel_id"), cap=80) is None:
                return u.inv(tid, "bad_input")
            lat = u.int_in(p.get("lat_e6"), -90000000, 90000000)
            lon = u.int_in(p.get("lon_e6"), -180000000, 180000000)
            gu = u.int_in(p.get("gauge_mm_x10"), 1, 100000)
            dt = u.parse_date(p.get("captured_date"))
            ws = p.get("witness_signed")
            if lat is None or lon is None or gu is None or dt is None or not isinstance(ws, bool):
                return u.inv(tid, "bad_input")
            if dt > demo or (lat == 0 and lon == 0) or not ws:
                issues += 1
        return {"task_id": tid, "status": "valid", "photo_count": len(photos), "issue_count": issues, "complete": issues == 0}

    def fn_render_proctor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("mdd_kg_m3", "opt_moisture_bp", "min_compaction_bp") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        mdd = u.int_in(d.get("mdd_kg_m3"), 500, 5000)
        opt = u.int_in(d.get("opt_moisture_bp"), 0, 100000)
        mc = u.int_in(d.get("min_compaction_bp"), 1, 20000)
        if mdd is None or opt is None or mc is None:
            return u.inv(tid, "bad_input")
        hj = d.get("samples") is not None
        hc = d.get("samples_csv") is not None
        if hj and hc:
            return u.inv(tid, "bad_input")
        if not hj and not hc:
            return u.need(tid, ["samples"])
        pairs = []
        if hj:
            raw = d.get("samples")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_input")
            for row in raw:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                a = u.int_in(row[0], 500, 5000)
                b = u.int_in(row[1], 0, 100000)
                if a is None or b is None:
                    return u.inv(tid, "bad_input")
                pairs.append((a, b))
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
                a = u.csv_int(row[0], 500, 5000)
                b = u.csv_int(row[1], 0, 100000)
                if a is None or b is None:
                    return u.inv(tid, "bad_input")
                pairs.append((a, b))
        fail = 0
        minc = None
        maxd = 0
        for a, b in pairs:
            comp = u.div_he(a * 10000, mdd)
            dif = b - opt
            ad = -dif if dif < 0 else dif
            if comp < mc or ad > 200:
                fail += 1
            if minc is None or comp < minc:
                minc = comp
            if ad > maxd:
                maxd = ad
        return {"task_id": tid, "status": "valid", "row_count": len(pairs), "pass": fail == 0, "fail_count": fail, "min_compaction_bp": minc, "max_abs_moisture_delta_bp": maxd}

    def fn_render_pex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("room_area_sqft", "heat_load_btu", "spacing_in", "delta_t_f", "max_loop_ft")
        miss = [k for k in names if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        area = u.int_in(d.get("room_area_sqft"), 1, 10**9)
        heat = u.int_in(d.get("heat_load_btu"), 0, 10**12)
        sp = u.int_in(d.get("spacing_in"), 1, 48)
        dt = u.int_in(d.get("delta_t_f"), 1, 100)
        ml = u.int_in(d.get("max_loop_ft"), 1, 300)
        if area is None or heat is None or sp is None or dt is None or ml is None:
            return u.inv(tid, "bad_input")
        pipe_ft = (area * 12 + sp - 1) // sp
        loops = (pipe_ft + ml - 1) // ml
        loop_ft = (pipe_ft + loops - 1) // loops
        if loop_ft > ml or loop_ft > 300:
            return u.inv(tid, "bad_input")
        tot_gpm = u.div_he(heat * 2, dt)
        gpm_loop = u.div_he(tot_gpm, loops)
        return {"task_id": tid, "status": "valid", "loops": loops, "total_pipe_ft": pipe_ft, "loop_length_ft": loop_ft, "gpm_milli_per_loop": gpm_loop, "total_ports": loops * 2}

    def fn_render_rebar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("bars") is None:
            return u.need(tid, ["bars"])
        bars = d.get("bars")
        if not isinstance(bars, list) or len(bars) == 0 or len(bars) > 50:
            return u.inv(tid, "bad_input")
        weights = {3: 376, 4: 668, 5: 1043, 6: 1502, 7: 2044, 8: 2670, 9: 3400, 10: 4303, 11: 5313}
        total_len = 0
        total_w = 0
        total_cnt = 0
        for p in bars:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_input")
            sz = u.int_in(p.get("size"), 3, 11)
            ln = u.int_in(p.get("length_in"), 1, 10**7)
            ct = u.int_in(p.get("count"), 1, 10**6)
            h9 = u.int_in(p.get("hooks90"), 0, 1000)
            h18 = u.int_in(p.get("hooks180"), 0, 1000)
            sp = u.int_in(p.get("splices"), 0, 1000)
            if sz is None or ln is None or ct is None or h9 is None or h18 is None or sp is None:
                return u.inv(tid, "bad_input")
            db = sz * 125
            len_mil = ln * 1000 + h9 * 12 * db + h18 * 4 * db + sp * 40 * db
            total_len += len_mil * ct
            total_w += u.div_he(len_mil * weights[sz] * ct, 12000)
            total_cnt += ct
        return {"task_id": tid, "status": "valid", "placements": len(bars), "bar_count": total_cnt, "total_length_ft_milli": u.div_he(total_len, 12), "weight_milli_lb": total_w, "milli_tons": u.div_he(total_w, 2000)}

    RENDER_FNS = {
        "mfg-ppi-enr-escalation-adjust": fn_render_ppi,
        "mfg-precon-crack-survey-index": fn_render_precon,
        "mfg-proctor-nuclear-density-qa": fn_render_proctor,
        "mfg-radiant-pex-loop-manifold": fn_render_pex,
        "mfg-rebar-bar-schedule-tonnage": fn_render_rebar,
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
