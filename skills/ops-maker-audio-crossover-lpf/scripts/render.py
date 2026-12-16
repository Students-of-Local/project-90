#!/usr/bin/env python3
"""Deterministic renderer for ops-maker-audio-crossover-lpf (10 maker engineering standards)."""
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import json
import math
from pathlib import Path
import sys
from typing import Any

ROUTE_MAP = {
    "ops-maker-audio-crossover-lpf": "crossover_lpf",
    "ops-maker-camera-timelapse-plan": "timelapse_plan",
    "ops-maker-candle-wax-fragrance": "candle_wax",
    "ops-maker-ceramics-kiln-shrink": "kiln_shrink",
    "ops-maker-coax-cable-loss-db": "coax_loss",
    "ops-maker-fiber-attenuation-budget": "fiber_budget",
    "ops-maker-mitre-bevel-angle": "mitre_bevel",
    "ops-maker-wood-boardfoot-cost": "boardfoot_cost",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-maker-audio-crossover-lpf": ("r_ohm", "fc_hz", "order"),
    "ops-maker-camera-timelapse-plan": ("event_duration_min", "clip_duration_sec", "fps", "raw_mb_per_frame"),
    "ops-maker-candle-wax-fragrance": ("jar_fill_ml", "wax_sg", "fragrance_pct", "jar_count"),
    "ops-maker-ceramics-kiln-shrink": ("shrinkage_pct", "mode", "dimensions_mm"),
    "ops-maker-coax-cable-loss-db": ("tx_watts", "cable_length_ft", "loss_db_per_100ft", "antenna_gain_dbi", "connector_loss_db"),
    "ops-maker-fiber-attenuation-budget": (
        "length_km", "fiber_loss_db_per_km", "splice_count", "splice_loss_db",
        "connector_pairs", "connector_loss_db", "tx_power_dbm", "rx_sensitivity_dbm", "safety_margin_db",
    ),
    "ops-maker-mitre-bevel-angle": ("sides", "tilt_deg"),
    "ops-maker-wood-boardfoot-cost": ("pieces", "waste_pct", "price_per_bdft"),
}

OPT_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-maker-audio-crossover-lpf": ("alignment",),
    "ops-maker-camera-timelapse-plan": ("max_shutter_sec", "shots_per_battery"),
    "ops-maker-ceramics-kiln-shrink": ("glaze_sg",),
    "ops-maker-coax-cable-loss-db": ("freq_mhz", "loss_curve_db_per_100ft"),
}

PI50 = Decimal("3.1415926535897932384626433832795028841971693993751")
SD_CARDS = (8, 16, 32, 64, 128, 256, 512, 1024, 2048)
VALID_FPS = frozenset({24, 25, 30, 50, 60})
VALID_DRIVERS = frozenset({"TMC2208", "TMC2209", "TMC2225", "TMC2226"})


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dup, parse_constant=_no_const)


def _dec(val: Any, lo: Decimal, hi: Decimal) -> Decimal | None:
    if type(val) not in (int, float):
        return None
    if isinstance(val, float) and not math.isfinite(val):
        return None
    s = str(val)
    if len(s) > 32:
        return None
    try:
        d = Decimal(s)
    except InvalidOperation:
        return None
    if not d.is_finite() or d < lo or d > hi:
        return None
    if d != 0 and abs(d) < Decimal("1e-9"):
        return None
    return d


def _int_in(val: Any, lo: int, hi: int) -> int | None:
    if type(val) is not int:
        return None
    return val if lo <= val <= hi else None


def _q(d: Decimal, places: str) -> float:
    val = float(d.quantize(Decimal(places), rounding=ROUND_HALF_UP))
    return 0.0 if val == 0.0 else val


def _err(tid: str, code: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": code}


def _d_sin_cos(rad: Decimal) -> tuple[Decimal, Decimal]:
    with localcontext() as ctx:
        ctx.prec = 55
        s = Decimal(0)
        c = Decimal(0)
        x2 = rad * rad
        term_s = rad
        term_c = Decimal(1)
        for k in range(45):
            s += term_s
            c += term_c
            term_s = -term_s * x2 / Decimal((2 * k + 2) * (2 * k + 3))
            term_c = -term_c * x2 / Decimal((2 * k + 1) * (2 * k + 2))
            if abs(term_s) < Decimal("1e-52") and abs(term_c) < Decimal("1e-52"):
                break
        return +s, +c


def _d_atan(x: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 55
        if x < 0:
            return -_d_atan(-x)
        if x > Decimal(1):
            return PI50 / Decimal(2) - _d_atan(Decimal(1) / x)
        # Halve argument twice so |y| <= 0.27 for rapid convergence
        y = x
        scale = Decimal(1)
        for _ in range(3):
            y = y / (Decimal(1) + (Decimal(1) + y * y).sqrt())
            scale *= Decimal(2)
        y2 = y * y
        term = y
        total = Decimal(0)
        for k in range(80):
            add = term / Decimal(2 * k + 1)
            total += add
            term = -term * y2
            if abs(add) < Decimal("1e-52"):
                break
        return +(total * scale)


def _d_asin(x: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 55
        if x >= Decimal(1):
            return PI50 / Decimal(2)
        if x <= Decimal(-1):
            return -PI50 / Decimal(2)
        return _d_atan(x / (Decimal(1) - x * x).sqrt())


def _check_fields(tid: str, payload: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if payload is None:
        return None, {"task_id": tid, "status": "needs_more_data", "missing": sorted(REQ_FIELDS[tid])}
    if not isinstance(payload, dict):
        return None, _err(tid, "BAD_PAYLOAD")
    if tid == "ops-maker-coax-cable-loss-db" and "loss_db_per_100ft" not in payload and ("freq_mhz" in payload or "loss_curve_db_per_100ft" in payload):
        req = ("tx_watts", "cable_length_ft", "freq_mhz", "loss_curve_db_per_100ft", "antenna_gain_dbi", "connector_loss_db")
        missing = sorted(k for k in req if k not in payload or payload[k] is None)
        if missing:
            return None, {"task_id": tid, "status": "needs_more_data", "missing": missing}
        if set(payload.keys()) - set(req):
            return None, _err(tid, "UNKNOWN_KEY")
        return payload, None
    missing = sorted(k for k in REQ_FIELDS[tid] if k not in payload or payload[k] is None)
    if missing:
        return None, {"task_id": tid, "status": "needs_more_data", "missing": missing}
    allowed = set(REQ_FIELDS[tid]) | set(OPT_FIELDS.get(tid, ()))
    if set(payload.keys()) - allowed:
        return None, _err(tid, "UNKNOWN_KEY")
    return payload, None


def _run_crossover(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    r = _dec(p["r_ohm"], Decimal("1"), Decimal("100"))
    fc = _dec(p["fc_hz"], Decimal("20"), Decimal("20000"))
    order = _int_in(p["order"], 1, 2)
    align = p.get("alignment", "butterworth")
    if align is None:
        align = "butterworth"
    if not isinstance(align, str) or align not in ("butterworth", "linkwitz_riley"):
        return _err(tid, "BAD_PARAMS")
    if r is None or fc is None or order is None:
        return _err(tid, "BAD_PARAMS")
    if align == "linkwitz_riley" and order != 2:
        return _err(tid, "BAD_PARAMS")
    with localcontext() as ctx:
        ctx.prec = 50
        w = Decimal(2) * PI50 * fc
        if align == "linkwitz_riley":
            l_mh = (Decimal(2) * r / w) * Decimal(1000)
            c_uf = (Decimal(1) / (Decimal(2) * w * r)) * Decimal(1000000)
            topo = "linkwitz_riley_2nd"
        elif order == 1:
            l_mh = (r / w) * Decimal(1000)
            c_uf = (Decimal(1) / (w * r)) * Decimal(1000000)
            topo = "butterworth_1st"
        else:
            rt2 = Decimal(2).sqrt()
            l_mh = (rt2 * r / w) * Decimal(1000)
            c_uf = (Decimal(1) / (rt2 * w * r)) * Decimal(1000000)
            topo = "butterworth_2nd"
    return {
        "task_id": tid,
        "status": "valid",
        "topology": topo,
        "order": order,
        "inductor_mh": _q(l_mh, "0.0001"),
        "capacitor_uf": _q(c_uf, "0.0001"),
    }


def _run_timelapse(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ev_min = _dec(p["event_duration_min"], Decimal("1"), Decimal("10080"))
    clip_s = _int_in(p["clip_duration_sec"], 1, 3600)
    fps = _int_in(p["fps"], 24, 60)
    raw_mb = _dec(p["raw_mb_per_frame"], Decimal("0.5"), Decimal("500"))
    if ev_min is None or clip_s is None or fps is None or fps not in VALID_FPS or raw_mb is None:
        return _err(tid, "BAD_PARAMS")
    max_shutter: Decimal | None = None
    if "max_shutter_sec" in p and p["max_shutter_sec"] is not None:
        max_shutter = _dec(p["max_shutter_sec"], Decimal("0.001"), Decimal("600"))
        if max_shutter is None:
            return _err(tid, "BAD_PARAMS")
    shots_bat: int | None = None
    if "shots_per_battery" in p and p["shots_per_battery"] is not None:
        shots_bat = _int_in(p["shots_per_battery"], 10, 10000)
        if shots_bat is None:
            return _err(tid, "BAD_PARAMS")
    frames = clip_s * fps
    with localcontext() as ctx:
        ctx.prec = 50
        interval = (ev_min * Decimal(60)) / Decimal(frames)
        storage_gb = (Decimal(frames) * raw_mb) / Decimal(1024)
        rhs = Decimal(frames) * raw_mb * Decimal(11)
    card = next((c for c in SD_CARDS if Decimal(c) * Decimal(10240) >= rhs), None)
    if card is None:
        return _err(tid, "BAD_PARAMS")
    out: dict[str, Any] = {
        "task_id": tid,
        "status": "valid",
        "total_frames": frames,
        "interval_sec": _q(interval, "0.001"),
        "total_storage_gb": _q(storage_gb, "0.001"),
        "recommended_card_gb": card,
    }
    if max_shutter is not None:
        out["shutter_safe"] = (ev_min * Decimal(60) * Decimal(4)) >= (Decimal(frames) * max_shutter * Decimal(5))
    if shots_bat is not None:
        out["battery_packs_needed"] = (frames + shots_bat - 1) // shots_bat
    return out


def _run_candle(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ml = _dec(p["jar_fill_ml"], Decimal("10"), Decimal("5000"))
    sg = _dec(p["wax_sg"], Decimal("0.7"), Decimal("1.1"))
    fpct = _dec(p["fragrance_pct"], Decimal("0"), Decimal("15"))
    cnt = _int_in(p["jar_count"], 1, 1000)
    if ml is None or sg is None or fpct is None or cnt is None:
        return _err(tid, "BAD_PARAMS")
    with localcontext() as ctx:
        ctx.prec = 50
        per_tot = ml * sg
        denom = Decimal(1) + fpct / Decimal(100)
        per_wax = per_tot / denom
        per_oil = per_tot - per_wax
        b_tot = per_tot * Decimal(cnt)
        b_wax = b_tot / denom
        b_oil = b_tot - b_wax
    return {
        "task_id": tid,
        "status": "valid",
        "jar_count": cnt,
        "per_jar_total_g": _q(per_tot, "0.01"),
        "per_jar_wax_g": _q(per_wax, "0.01"),
        "per_jar_oil_g": _q(per_oil, "0.01"),
        "batch_total_g": _q(b_tot, "0.01"),
        "batch_wax_g": _q(b_wax, "0.01"),
        "batch_oil_g": _q(b_oil, "0.01"),
    }


def _run_kiln(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    spct = _dec(p["shrinkage_pct"], Decimal("0.1"), Decimal("30"))
    mode = p["mode"]
    dims = p["dimensions_mm"]
    if spct is None or not isinstance(mode, str) or mode not in ("wet_to_fired", "fired_to_wet"):
        return _err(tid, "BAD_PARAMS")
    if not isinstance(dims, dict) or not (1 <= len(dims) <= 16):
        return _err(tid, "BAD_PARAMS")
    glaze_out: dict[str, Any] | None = None
    if "glaze_sg" in p and p["glaze_sg"] is not None:
        g = p["glaze_sg"]
        if not isinstance(g, dict) or set(g.keys()) != {"current_sg", "target_sg", "volume_ml"}:
            return _err(tid, "BAD_PARAMS")
        csg = _dec(g["current_sg"], Decimal("1.05"), Decimal("2.2"))
        tsg = _dec(g["target_sg"], Decimal("1.05"), Decimal("2.2"))
        vol = _dec(g["volume_ml"], Decimal("10"), Decimal("50000"))
        if csg is None or tsg is None or vol is None:
            return _err(tid, "BAD_PARAMS")
        with localcontext() as ctx:
            ctx.prec = 50
            if csg > tsg:
                water = vol * (csg - tsg) / (tsg - Decimal(1))
                glaze_out = {"action": "add_water", "water_add_ml": _q(water, "0.1")}
            elif csg == tsg:
                glaze_out = {"action": "exact_match", "water_add_ml": 0.0}
            else:
                glaze_out = {"action": "thicken_or_decant", "water_add_ml": 0.0}
    with localcontext() as ctx:
        ctx.prec = 50
        k = Decimal(1) - spct / Decimal(100)
        out_dims: dict[str, float] = {}
        for name in sorted(dims.keys()):
            if not isinstance(name, str) or not name.strip() or not name.isascii() or name != name.strip():
                return _err(tid, "BAD_PARAMS")
            dv = _dec(dims[name], Decimal("1"), Decimal("2000"))
            if dv is None:
                return _err(tid, "BAD_PARAMS")
            out_dims[name] = _q(dv * k if mode == "wet_to_fired" else dv / k, "0.01")
        vol_ret = (k * k * k) * Decimal(100)
    out: dict[str, Any] = {
        "task_id": tid,
        "status": "valid",
        "mode": mode,
        "linear_factor": _q(k, "0.0001"),
        "volume_retention_pct": _q(vol_ret, "0.01"),
        "converted_mm": out_dims,
    }
    if glaze_out is not None:
        out["glaze_adjustment"] = glaze_out
    return out


def _run_coax(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    tx = _dec(p["tx_watts"], Decimal("0.01"), Decimal("2000"))
    ft = _dec(p["cable_length_ft"], Decimal("1"), Decimal("5000"))
    gain = _dec(p["antenna_gain_dbi"], Decimal("-10"), Decimal("40"))
    closs = _dec(p["connector_loss_db"], Decimal("0"), Decimal("10"))
    if None in (tx, ft, gain, closs):
        return _err(tid, "BAD_PARAMS")
    assert tx is not None and ft is not None and gain is not None and closs is not None
    interp_l100: Decimal | None = None
    if "loss_db_per_100ft" in p:
        if "freq_mhz" in p or "loss_curve_db_per_100ft" in p:
            return _err(tid, "BAD_PARAMS")
        l100 = _dec(p["loss_db_per_100ft"], Decimal("0.01"), Decimal("50"))
        if l100 is None:
            return _err(tid, "BAD_PARAMS")
    else:
        fmhz = _dec(p["freq_mhz"], Decimal("1"), Decimal("10000"))
        curve = p["loss_curve_db_per_100ft"]
        if fmhz is None or not isinstance(curve, list) or not (2 <= len(curve) <= 32):
            return _err(tid, "BAD_PARAMS")
        pts: list[tuple[Decimal, Decimal]] = []
        seen_f: set[Decimal] = set()
        for pt in curve:
            if not isinstance(pt, dict) or set(pt.keys()) != {"freq_mhz", "db_per_100ft"}:
                return _err(tid, "BAD_PARAMS")
            pf = _dec(pt["freq_mhz"], Decimal("1"), Decimal("10000"))
            pa = _dec(pt["db_per_100ft"], Decimal("0.01"), Decimal("50"))
            if pf is None or pa is None or pf in seen_f:
                return _err(tid, "BAD_PARAMS")
            seen_f.add(pf)
            pts.append((pf, pa))
        pts.sort(key=lambda x: x[0])
        if fmhz < pts[0][0] or fmhz > pts[-1][0]:
            return _err(tid, "BAD_PARAMS")
        l100 = None
        for i in range(len(pts) - 1):
            f0, a0 = pts[i]
            f1, a1 = pts[i + 1]
            if f0 <= fmhz <= f1:
                with localcontext() as ctx:
                    ctx.prec = 50
                    l100 = a0 + (a1 - a0) * (fmhz - f0) / (f1 - f0)
                break
        if l100 is None:
            return _err(tid, "BAD_PARAMS")
        interp_l100 = l100
    with localcontext() as ctx:
        ctx.prec = 50
        ln10 = Decimal(10).ln()
        feed_loss = (ft * l100) / Decimal(100)
        tot_loss = feed_loss + closs
        net_dbi = gain - tot_loss
        ant_w = tx * ((-tot_loss / Decimal(10)) * ln10).exp()
        eirp_w = tx * ((net_dbi / Decimal(10)) * ln10).exp()
        erp_w = tx * (((net_dbi - Decimal("2.15")) / Decimal(10)) * ln10).exp()
    out: dict[str, Any] = {
        "task_id": tid,
        "status": "valid",
        "feedline_loss_db": _q(feed_loss, "0.001"),
        "total_loss_db": _q(tot_loss, "0.001"),
        "net_gain_dbi": _q(net_dbi, "0.001"),
        "antenna_input_watts": _q(ant_w, "0.0001"),
        "eirp_watts": _q(eirp_w, "0.0001"),
        "erp_watts": _q(erp_w, "0.0001"),
    }
    if interp_l100 is not None:
        out["interpolated_loss_db_per_100ft"] = _q(interp_l100, "0.001")
    return out


def _run_fiber(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    km = _dec(p["length_km"], Decimal("0.01"), Decimal("200"))
    fl = _dec(p["fiber_loss_db_per_km"], Decimal("0.1"), Decimal("10"))
    sc = _int_in(p["splice_count"], 0, 100)
    sl = _dec(p["splice_loss_db"], Decimal("0"), Decimal("2"))
    cp = _int_in(p["connector_pairs"], 0, 50)
    cl = _dec(p["connector_loss_db"], Decimal("0"), Decimal("3"))
    tx = _dec(p["tx_power_dbm"], Decimal("-20"), Decimal("20"))
    rx = _dec(p["rx_sensitivity_dbm"], Decimal("-40"), Decimal("0"))
    sm = _dec(p["safety_margin_db"], Decimal("0"), Decimal("15"))
    if None in (km, fl, sc, sl, cp, cl, tx, rx, sm):
        return _err(tid, "BAD_PARAMS")
    assert km is not None and fl is not None and sc is not None and sl is not None
    assert cp is not None and cl is not None and tx is not None and rx is not None and sm is not None
    if tx <= rx:
        return _err(tid, "BAD_PARAMS")
    with localcontext() as ctx:
        ctx.prec = 50
        f_loss = km * fl
        tot_loss = f_loss + Decimal(sc) * sl + Decimal(cp) * cl
        exp_rx = tx - tot_loss
        budget = tx - rx
        headroom = exp_rx - rx - sm
        passed = headroom >= Decimal(0)
    return {
        "task_id": tid,
        "status": "valid",
        "fiber_loss_db": _q(f_loss, "0.001"),
        "total_loss_db": _q(tot_loss, "0.001"),
        "power_budget_db": _q(budget, "0.001"),
        "expected_rx_dbm": _q(exp_rx, "0.001"),
        "headroom_db": _q(headroom, "0.001"),
        "pass_budget": passed,
    }


def _run_mitre(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    sides = _int_in(p["sides"], 3, 36)
    tilt = _dec(p["tilt_deg"], Decimal("0"), Decimal("75"))
    if sides is None or tilt is None:
        return _err(tid, "BAD_PARAMS")
    with localcontext() as ctx:
        ctx.prec = 55
        alpha = PI50 / Decimal(sides)
        t_rad = tilt * PI50 / Decimal(180)
        sa, ca = _d_sin_cos(alpha)
        st, ct = _d_sin_cos(t_rad)
        miter = _d_atan(ct * (sa / ca)) * Decimal(180) / PI50
        bevel = _d_asin(st * sa) * Decimal(180) / PI50
        interior = (Decimal(sides - 2) * Decimal(180)) / Decimal(sides)
    return {
        "task_id": tid,
        "status": "valid",
        "sides": sides,
        "interior_corner_deg": _q(interior, "0.001"),
        "miter_deg": _q(miter, "0.001"),
        "bevel_deg": _q(bevel, "0.001"),
    }


def _run_boardfoot(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    pieces = p["pieces"]
    waste = _dec(p["waste_pct"], Decimal("0"), Decimal("50"))
    price = _dec(p["price_per_bdft"], Decimal("0.5"), Decimal("500"))
    if not isinstance(pieces, list) or not (1 <= len(pieces) <= 64) or waste is None or price is None:
        return _err(tid, "BAD_PARAMS")
    seen: set[str] = set()
    with localcontext() as ctx:
        ctx.prec = 50
        net_num = Decimal(0)
        total_qty = 0
        for item in pieces:
            if not isinstance(item, dict) or set(item.keys()) != {"id", "thickness_in", "width_in", "length_in", "qty"}:
                return _err(tid, "BAD_PARAMS")
            pid = item["id"]
            if not isinstance(pid, str) or not pid.strip() or not pid.isascii() or pid != pid.strip() or pid in seen:
                return _err(tid, "BAD_PARAMS")
            seen.add(pid)
            t = _dec(item["thickness_in"], Decimal("0.25"), Decimal("12"))
            w = _dec(item["width_in"], Decimal("0.5"), Decimal("48"))
            l = _dec(item["length_in"], Decimal("1"), Decimal("240"))
            qty = _int_in(item["qty"], 1, 1000)
            if None in (t, w, l, qty):
                return _err(tid, "BAD_PARAMS")
            assert t is not None and w is not None and l is not None and qty is not None
            net_num += t * w * l * Decimal(qty)
            total_qty += qty
        net = net_num / Decimal(144)
        gross_num = net_num * (Decimal(100) + waste)
        gross = gross_num / Decimal(14400)
        q_int, rem = divmod(gross_num, Decimal(14400))
        order_bdft = int(q_int) if rem == 0 else int(q_int) + 1
        est_cost = (gross_num * price) / Decimal(14400)
        ord_cost = Decimal(order_bdft) * price
    return {
        "task_id": tid,
        "status": "valid",
        "piece_count": total_qty,
        "net_bdft": _q(net, "0.001"),
        "gross_bdft": _q(gross, "0.001"),
        "order_bdft": order_bdft,
        "estimated_cost_usd": _q(est_cost, "0.01"),
        "order_cost_usd": _q(ord_cost, "0.01"),
    }


DISPATCH = {
    "ops-maker-audio-crossover-lpf": _run_crossover,
    "ops-maker-camera-timelapse-plan": _run_timelapse,
    "ops-maker-candle-wax-fragrance": _run_candle,
    "ops-maker-ceramics-kiln-shrink": _run_kiln,
    "ops-maker-coax-cable-loss-db": _run_coax,
    "ops-maker-fiber-attenuation-budget": _run_fiber,
    "ops-maker-mitre-bevel-angle": _run_mitre,
    "ops-maker-wood-boardfoot-cost": _run_boardfoot,
}


def parse_envelope(raw: str) -> tuple[str, dict[str, Any]]:
    lines = raw.strip().splitlines()
    if len(lines) < 4 or not lines[0].startswith("TASK: ") or lines[1] != "BEGIN_DOC" or lines[-1] != "END_DOC":
        raise ValueError("INVALID_ENVELOPE")
    tid = lines[0][6:].strip()
    if tid not in ROUTE_MAP:
        raise ValueError("UNKNOWN_TASK")
    body_lines = lines[2:-1]
    if any(ln in ("BEGIN_DOC", "END_DOC") or ln.startswith("TASK: ") for ln in body_lines):
        raise ValueError("INVALID_ENVELOPE")
    obj = _loads("\n".join(body_lines))
    if not isinstance(obj, dict) or len(obj) != 1:
        raise ValueError("INVALID_JSON_WRAPPER")
    if ROUTE_MAP[tid] not in obj:
        raise ValueError("ROUTE_MISMATCH")
    return tid, obj


def render(raw: str) -> str:
    tid, obj = parse_envelope(raw)
    payload, early = _check_fields(tid, obj[ROUTE_MAP[tid]])
    res = early if early is not None else DISPATCH[tid](tid, payload)  # type: ignore[arg-type]
    return json.dumps(res, separators=(",", ":"), ensure_ascii=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=None)
    args = parser.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    try:
        out = render(raw)
    except Exception as exc:
        sys.stdout.write(f"RENDER_ERROR: {exc}\n")
        return 1
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
