#!/usr/bin/env python3
"""Independent verifier for ops-maker-audio-crossover-lpf (10 maker engineering standards)."""
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from fractions import Fraction
import json
import math
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK = {
    "crossover_lpf": "ops-maker-audio-crossover-lpf",
    "timelapse_plan": "ops-maker-camera-timelapse-plan",
    "candle_wax": "ops-maker-candle-wax-fragrance",
    "kiln_shrink": "ops-maker-ceramics-kiln-shrink",
    "coax_loss": "ops-maker-coax-cable-loss-db",
    "fiber_budget": "ops-maker-fiber-attenuation-budget",
    "mitre_bevel": "ops-maker-mitre-bevel-angle",
    "boardfoot_cost": "ops-maker-wood-boardfoot-cost",
}

REQUIRED: dict[str, set[str]] = {
    "ops-maker-audio-crossover-lpf": {"r_ohm", "fc_hz", "order"},
    "ops-maker-camera-timelapse-plan": {"event_duration_min", "clip_duration_sec", "fps", "raw_mb_per_frame"},
    "ops-maker-candle-wax-fragrance": {"jar_fill_ml", "wax_sg", "fragrance_pct", "jar_count"},
    "ops-maker-ceramics-kiln-shrink": {"shrinkage_pct", "mode", "dimensions_mm"},
    "ops-maker-coax-cable-loss-db": {"tx_watts", "cable_length_ft", "loss_db_per_100ft", "antenna_gain_dbi", "connector_loss_db"},
    "ops-maker-fiber-attenuation-budget": {
        "length_km", "fiber_loss_db_per_km", "splice_count", "splice_loss_db",
        "connector_pairs", "connector_loss_db", "tx_power_dbm", "rx_sensitivity_dbm", "safety_margin_db",
    },
    "ops-maker-mitre-bevel-angle": {"sides", "tilt_deg"},
    "ops-maker-wood-boardfoot-cost": {"pieces", "waste_pct", "price_per_bdft"},
}

OPTIONAL: dict[str, set[str]] = {
    "ops-maker-audio-crossover-lpf": {"alignment"},
    "ops-maker-camera-timelapse-plan": {"max_shutter_sec", "shots_per_battery"},
    "ops-maker-ceramics-kiln-shrink": {"glaze_sg"},
    "ops-maker-coax-cable-loss-db": {"freq_mhz", "loss_curve_db_per_100ft"},
}

_PI = Decimal("3.1415926535897932384626433832795028841971693993751")
_CARDS = (8, 16, 32, 64, 128, 256, 512, 1024, 2048)
_FPS = {24, 25, 30, 50, 60}
_DRIVERS = {"TMC2208", "TMC2209", "TMC2225", "TMC2226"}


def _strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate key")
        d[k] = v
    return d


def _strict_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_strict_pairs, parse_constant=_strict_const)


def _strict_eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_strict_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return math.isfinite(a) and math.isfinite(b) and a == b
    return a == b


def _frac(val: Any, lo: Fraction, hi: Fraction) -> Fraction | None:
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
    if not d.is_finite():
        return None
    if d != 0 and abs(d) < Decimal("1e-9"):
        return None
    f = Fraction(d)
    return f if lo <= f <= hi else None


def _pint(val: Any, lo: int, hi: int) -> int | None:
    if type(val) is not int:
        return None
    return val if lo <= val <= hi else None


def _r_frac(f: Fraction, dp: int) -> float:
    sc = 10 ** dp
    num = f.numerator * sc
    den = f.denominator
    neg = num < 0
    anum = -num if neg else num
    q, r = divmod(anum, den)
    if r * 2 >= den:
        q += 1
    if neg:
        q = -q
    out = float(Decimal(q) / Decimal(sc))
    return 0.0 if out == 0.0 else out


def _r_dec(d: Decimal, places: str) -> float:
    out = float(d.quantize(Decimal(places), rounding=ROUND_HALF_UP))
    return 0.0 if out == 0.0 else out


def _bad(tid: str, code: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": code}


def _trig_sc(rad: Decimal) -> tuple[Decimal, Decimal]:
    with localcontext() as ctx:
        ctx.prec = 55
        s, c = Decimal(0), Decimal(0)
        x2 = rad * rad
        ts, tc = rad, Decimal(1)
        for i in range(45):
            s += ts
            c += tc
            ts = -ts * x2 / Decimal((2 * i + 2) * (2 * i + 3))
            tc = -tc * x2 / Decimal((2 * i + 1) * (2 * i + 2))
            if abs(ts) < Decimal("1e-52") and abs(tc) < Decimal("1e-52"):
                break
        return +s, +c


def _atan_d(x: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 55
        if x < 0:
            return -_atan_d(-x)
        if x > 1:
            return _PI / 2 - _atan_d(Decimal(1) / x)
        y = x
        m = Decimal(1)
        for _ in range(3):
            y = y / (Decimal(1) + (Decimal(1) + y * y).sqrt())
            m *= 2
        y2 = y * y
        t = y
        acc = Decimal(0)
        for k in range(80):
            term = t / Decimal(2 * k + 1)
            acc += term
            t = -t * y2
            if abs(term) < Decimal("1e-52"):
                break
        return +(acc * m)


def _v_crossover(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    r = _frac(p["r_ohm"], Fraction(1), Fraction(100))
    fc = _frac(p["fc_hz"], Fraction(20), Fraction(20000))
    order = _pint(p["order"], 1, 2)
    align = p.get("alignment", "butterworth")
    if align is None:
        align = "butterworth"
    if not isinstance(align, str) or align not in ("butterworth", "linkwitz_riley"):
        return _bad(tid, "BAD_PARAMS")
    if None in (r, fc, order) or (align == "linkwitz_riley" and order != 2):
        return _bad(tid, "BAD_PARAMS")
    assert r is not None and fc is not None and order is not None
    with localcontext() as ctx:
        ctx.prec = 50
        rd = Decimal(r.numerator) / Decimal(r.denominator)
        fcd = Decimal(fc.numerator) / Decimal(fc.denominator)
        w = 2 * _PI * fcd
        if align == "linkwitz_riley":
            lmh = (2 * rd / w) * 1000
            cuf = (Decimal(1) / (2 * w * rd)) * 1000000
            topo = "linkwitz_riley_2nd"
        elif order == 1:
            lmh = (rd / w) * 1000
            cuf = (Decimal(1) / (w * rd)) * 1000000
            topo = "butterworth_1st"
        else:
            s2 = Decimal(2).sqrt()
            lmh = (s2 * rd / w) * 1000
            cuf = (Decimal(1) / (s2 * w * rd)) * 1000000
            topo = "butterworth_2nd"
    return {
        "task_id": tid, "status": "valid", "topology": topo, "order": order,
        "inductor_mh": _r_dec(lmh, "0.0001"), "capacitor_uf": _r_dec(cuf, "0.0001"),
    }


def _v_timelapse(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ev = _frac(p["event_duration_min"], Fraction(1), Fraction(10080))
    cs = _pint(p["clip_duration_sec"], 1, 3600)
    fps = _pint(p["fps"], 24, 60)
    mb = _frac(p["raw_mb_per_frame"], Fraction(1, 2), Fraction(500))
    if None in (ev, cs, fps, mb) or fps not in _FPS:
        return _bad(tid, "BAD_PARAMS")
    assert ev is not None and cs is not None and fps is not None and mb is not None
    msh = None
    if "max_shutter_sec" in p and p["max_shutter_sec"] is not None:
        msh = _frac(p["max_shutter_sec"], Fraction(1, 1000), Fraction(600))
        if msh is None:
            return _bad(tid, "BAD_PARAMS")
    spb = None
    if "shots_per_battery" in p and p["shots_per_battery"] is not None:
        spb = _pint(p["shots_per_battery"], 10, 10000)
        if spb is None:
            return _bad(tid, "BAD_PARAMS")
    frames = cs * fps
    interval = ev * 60 / frames
    gb = frames * mb / 1024
    need = gb * Fraction(11, 10)
    card = next((c for c in _CARDS if Fraction(c) >= need), None)
    if card is None:
        return _bad(tid, "BAD_PARAMS")
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid", "total_frames": frames,
        "interval_sec": _r_frac(interval, 3), "total_storage_gb": _r_frac(gb, 3),
        "recommended_card_gb": card,
    }
    if msh is not None:
        out["shutter_safe"] = interval >= msh * Fraction(5, 4)
    if spb is not None:
        out["battery_packs_needed"] = math.ceil(Fraction(frames, spb))
    return out


def _v_candle(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ml = _frac(p["jar_fill_ml"], Fraction(10), Fraction(5000))
    sg = _frac(p["wax_sg"], Fraction(7, 10), Fraction(11, 10))
    fp = _frac(p["fragrance_pct"], Fraction(0), Fraction(15))
    cnt = _pint(p["jar_count"], 1, 1000)
    if None in (ml, sg, fp, cnt):
        return _bad(tid, "BAD_PARAMS")
    assert ml is not None and sg is not None and fp is not None and cnt is not None
    pt = ml * sg
    den = 1 + fp / 100
    pw = pt / den
    po = pt - pw
    bt = pt * cnt
    bw = bt / den
    bo = bt - bw
    return {
        "task_id": tid, "status": "valid", "jar_count": cnt,
        "per_jar_total_g": _r_frac(pt, 2), "per_jar_wax_g": _r_frac(pw, 2), "per_jar_oil_g": _r_frac(po, 2),
        "batch_total_g": _r_frac(bt, 2), "batch_wax_g": _r_frac(bw, 2), "batch_oil_g": _r_frac(bo, 2),
    }


def _v_kiln(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    sp = _frac(p["shrinkage_pct"], Fraction(1, 10), Fraction(30))
    mode = p["mode"]
    dims = p["dimensions_mm"]
    if sp is None or not isinstance(mode, str) or mode not in ("wet_to_fired", "fired_to_wet") or not isinstance(dims, dict) or not (1 <= len(dims) <= 16):
        return _bad(tid, "BAD_PARAMS")
    glaze_out: dict[str, Any] | None = None
    if "glaze_sg" in p and p["glaze_sg"] is not None:
        g = p["glaze_sg"]
        if not isinstance(g, dict) or set(g.keys()) != {"current_sg", "target_sg", "volume_ml"}:
            return _bad(tid, "BAD_PARAMS")
        csg = _frac(g["current_sg"], Fraction(105, 100), Fraction(22, 10))
        tsg = _frac(g["target_sg"], Fraction(105, 100), Fraction(22, 10))
        vol = _frac(g["volume_ml"], Fraction(10), Fraction(50000))
        if None in (csg, tsg, vol):
            return _bad(tid, "BAD_PARAMS")
        assert csg is not None and tsg is not None and vol is not None
        if csg > tsg:
            glaze_out = {"action": "add_water", "water_add_ml": _r_frac(vol * (csg - tsg) / (tsg - 1), 1)}
        elif csg == tsg:
            glaze_out = {"action": "exact_match", "water_add_ml": 0.0}
        else:
            glaze_out = {"action": "thicken_or_decant", "water_add_ml": 0.0}
    k = 1 - sp / 100
    conv: dict[str, float] = {}
    for name in sorted(dims.keys()):
        if not isinstance(name, str) or not name.strip() or not name.isascii() or name != name.strip():
            return _bad(tid, "BAD_PARAMS")
        dv = _frac(dims[name], Fraction(1), Fraction(2000))
        if dv is None:
            return _bad(tid, "BAD_PARAMS")
        conv[name] = _r_frac(dv * k if mode == "wet_to_fired" else dv / k, 2)
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid", "mode": mode,
        "linear_factor": _r_frac(k, 4), "volume_retention_pct": _r_frac((k ** 3) * 100, 2),
        "converted_mm": conv,
    }
    if glaze_out is not None:
        out["glaze_adjustment"] = glaze_out
    return out


def _v_coax(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    tx = _frac(p["tx_watts"], Fraction(1, 100), Fraction(2000))
    ft = _frac(p["cable_length_ft"], Fraction(1), Fraction(5000))
    gain = _frac(p["antenna_gain_dbi"], Fraction(-10), Fraction(40))
    cl = _frac(p["connector_loss_db"], Fraction(0), Fraction(10))
    if None in (tx, ft, gain, cl):
        return _bad(tid, "BAD_PARAMS")
    assert tx is not None and ft is not None and gain is not None and cl is not None
    interp: Fraction | None = None
    if "loss_db_per_100ft" in p:
        if "freq_mhz" in p or "loss_curve_db_per_100ft" in p:
            return _bad(tid, "BAD_PARAMS")
        l100 = _frac(p["loss_db_per_100ft"], Fraction(1, 100), Fraction(50))
        if l100 is None:
            return _bad(tid, "BAD_PARAMS")
    else:
        fm = _frac(p["freq_mhz"], Fraction(1), Fraction(10000))
        curve = p["loss_curve_db_per_100ft"]
        if fm is None or not isinstance(curve, list) or not (2 <= len(curve) <= 32):
            return _bad(tid, "BAD_PARAMS")
        pts: list[tuple[Fraction, Fraction]] = []
        sf: set[Fraction] = set()
        for pt in curve:
            if not isinstance(pt, dict) or set(pt.keys()) != {"freq_mhz", "db_per_100ft"}:
                return _bad(tid, "BAD_PARAMS")
            pf = _frac(pt["freq_mhz"], Fraction(1), Fraction(10000))
            pa = _frac(pt["db_per_100ft"], Fraction(1, 100), Fraction(50))
            if pf is None or pa is None or pf in sf:
                return _bad(tid, "BAD_PARAMS")
            sf.add(pf)
            pts.append((pf, pa))
        pts.sort(key=lambda x: x[0])
        if fm < pts[0][0] or fm > pts[-1][0]:
            return _bad(tid, "BAD_PARAMS")
        l100 = None
        for i in range(len(pts) - 1):
            f0, a0 = pts[i]
            f1, a1 = pts[i + 1]
            if f0 <= fm <= f1:
                l100 = a0 + (a1 - a0) * (fm - f0) / (f1 - f0)
                break
        if l100 is None:
            return _bad(tid, "BAD_PARAMS")
        interp = l100
    feed = ft * l100 / 100
    tot = feed + cl
    net = gain - tot
    with localcontext() as ctx:
        ctx.prec = 50
        ln10 = Decimal(10).ln()
        txd = Decimal(tx.numerator) / Decimal(tx.denominator)
        totd = Decimal(tot.numerator) / Decimal(tot.denominator)
        netd = Decimal(net.numerator) / Decimal(net.denominator)
        ant = txd * ((-totd / 10) * ln10).exp()
        eirp = txd * ((netd / 10) * ln10).exp()
        erp = txd * (((netd - Decimal("2.15")) / 10) * ln10).exp()
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid",
        "feedline_loss_db": _r_frac(feed, 3), "total_loss_db": _r_frac(tot, 3), "net_gain_dbi": _r_frac(net, 3),
        "antenna_input_watts": _r_dec(ant, "0.0001"), "eirp_watts": _r_dec(eirp, "0.0001"), "erp_watts": _r_dec(erp, "0.0001"),
    }
    if interp is not None:
        out["interpolated_loss_db_per_100ft"] = _r_frac(interp, 3)
    return out


def _v_fiber(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    km = _frac(p["length_km"], Fraction(1, 100), Fraction(200))
    fl = _frac(p["fiber_loss_db_per_km"], Fraction(1, 10), Fraction(10))
    sc = _pint(p["splice_count"], 0, 100)
    sl = _frac(p["splice_loss_db"], Fraction(0), Fraction(2))
    cp = _pint(p["connector_pairs"], 0, 50)
    cl = _frac(p["connector_loss_db"], Fraction(0), Fraction(3))
    tx = _frac(p["tx_power_dbm"], Fraction(-20), Fraction(20))
    rx = _frac(p["rx_sensitivity_dbm"], Fraction(-40), Fraction(0))
    sm = _frac(p["safety_margin_db"], Fraction(0), Fraction(15))
    if None in (km, fl, sc, sl, cp, cl, tx, rx, sm):
        return _bad(tid, "BAD_PARAMS")
    assert km is not None and fl is not None and sc is not None and sl is not None
    assert cp is not None and cl is not None and tx is not None and rx is not None and sm is not None
    if tx <= rx:
        return _bad(tid, "BAD_PARAMS")
    floss = km * fl
    tloss = floss + sc * sl + cp * cl
    erx = tx - tloss
    bud = tx - rx
    hr = erx - rx - sm
    return {
        "task_id": tid, "status": "valid",
        "fiber_loss_db": _r_frac(floss, 3), "total_loss_db": _r_frac(tloss, 3),
        "power_budget_db": _r_frac(bud, 3), "expected_rx_dbm": _r_frac(erx, 3),
        "headroom_db": _r_frac(hr, 3), "pass_budget": hr >= 0,
    }


def _v_mitre(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    sides = _pint(p["sides"], 3, 36)
    tilt = _frac(p["tilt_deg"], Fraction(0), Fraction(75))
    if sides is None or tilt is None:
        return _bad(tid, "BAD_PARAMS")
    with localcontext() as ctx:
        ctx.prec = 55
        td = Decimal(tilt.numerator) / Decimal(tilt.denominator)
        alpha = _PI / Decimal(sides)
        trad = td * _PI / Decimal(180)
        sa, ca = _trig_sc(alpha)
        st, ct = _trig_sc(trad)
        miter = _atan_d(ct * sa / ca) * Decimal(180) / _PI
        sval = st * sa
        bevel = _atan_d(sval / (Decimal(1) - sval * sval).sqrt()) * Decimal(180) / _PI
    interior = Fraction((sides - 2) * 180, sides)
    return {
        "task_id": tid, "status": "valid", "sides": sides,
        "interior_corner_deg": _r_frac(interior, 3),
        "miter_deg": _r_dec(miter, "0.001"), "bevel_deg": _r_dec(bevel, "0.001"),
    }


def _v_boardfoot(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    pieces = p["pieces"]
    waste = _frac(p["waste_pct"], Fraction(0), Fraction(50))
    price = _frac(p["price_per_bdft"], Fraction(1, 2), Fraction(500))
    if not isinstance(pieces, list) or not (1 <= len(pieces) <= 64) or waste is None or price is None:
        return _bad(tid, "BAD_PARAMS")
    seen: set[str] = set()
    net = Fraction(0)
    qty_tot = 0
    for it in pieces:
        if not isinstance(it, dict) or set(it.keys()) != {"id", "thickness_in", "width_in", "length_in", "qty"}:
            return _bad(tid, "BAD_PARAMS")
        pid = it["id"]
        if not isinstance(pid, str) or not pid.strip() or not pid.isascii() or pid != pid.strip() or pid in seen:
            return _bad(tid, "BAD_PARAMS")
        seen.add(pid)
        t = _frac(it["thickness_in"], Fraction(1, 4), Fraction(12))
        w = _frac(it["width_in"], Fraction(1, 2), Fraction(48))
        l = _frac(it["length_in"], Fraction(1), Fraction(240))
        q = _pint(it["qty"], 1, 1000)
        if None in (t, w, l, q):
            return _bad(tid, "BAD_PARAMS")
        assert t is not None and w is not None and l is not None and q is not None
        net += (t * w * l * q) / 144
        qty_tot += q
    gross = net * (1 + waste / 100)
    ord_bf = math.ceil(gross)
    return {
        "task_id": tid, "status": "valid", "piece_count": qty_tot,
        "net_bdft": _r_frac(net, 3), "gross_bdft": _r_frac(gross, 3),
        "order_bdft": ord_bf, "estimated_cost_usd": _r_frac(gross * price, 2),
        "order_cost_usd": _r_frac(Fraction(ord_bf) * price, 2),
    }


EVALUATORS = {
    "ops-maker-audio-crossover-lpf": _v_crossover,
    "ops-maker-camera-timelapse-plan": _v_timelapse,
    "ops-maker-candle-wax-fragrance": _v_candle,
    "ops-maker-ceramics-kiln-shrink": _v_kiln,
    "ops-maker-coax-cable-loss-db": _v_coax,
    "ops-maker-fiber-attenuation-budget": _v_fiber,
    "ops-maker-mitre-bevel-angle": _v_mitre,
    "ops-maker-wood-boardfoot-cost": _v_boardfoot,
}


def recompute(case_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        obj = _loads(case_input.strip())
    except ValueError:
        return None, None
    if not isinstance(obj, dict) or len(obj) != 1:
        return None, None
    key = next(iter(obj.keys()))
    if key not in KEY_TO_TASK:
        return None, None
    tid = KEY_TO_TASK[key]
    payload = obj[key]
    if payload is None:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(REQUIRED[tid])}
    if not isinstance(payload, dict):
        return tid, _bad(tid, "BAD_PAYLOAD")
    if tid == "ops-maker-coax-cable-loss-db" and "loss_db_per_100ft" not in payload and ("freq_mhz" in payload or "loss_curve_db_per_100ft" in payload):
        req = {"tx_watts", "cable_length_ft", "freq_mhz", "loss_curve_db_per_100ft", "antenna_gain_dbi", "connector_loss_db"}
        missing = sorted(k for k in req if k not in payload or payload[k] is None)
        if missing:
            return tid, {"task_id": tid, "status": "needs_more_data", "missing": missing}
        if set(payload.keys()) - req:
            return tid, _bad(tid, "UNKNOWN_KEY")
        return tid, _v_coax(tid, payload)
    missing = sorted(k for k in REQUIRED[tid] if k not in payload or payload[k] is None)
    if missing:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": missing}
    if set(payload.keys()) - (REQUIRED[tid] | OPTIONAL.get(tid, set())):
        return tid, _bad(tid, "UNKNOWN_KEY")
    return tid, EVALUATORS[tid](tid, payload)


def check_runtime(case_input: str, output: str) -> list[str]:
    text = output.strip()
    if not text:
        return ["FIX: output must be a non-empty JSON object."]
    try:
        actual = _loads(text)
    except ValueError:
        return ["FIX: output must be valid JSON without markdown fences or duplicate keys."]
    if not isinstance(actual, dict):
        return ["FIX: output must be a JSON object."]
    tid = actual.get("task_id")
    if not isinstance(tid, str) or tid not in EVALUATORS:
        return ["FIX: choose one exact task_id from the routing table."]
    if not isinstance(case_input, str):
        return ["FIX: input artifact must be a JSON string."]
    etid, comp = recompute(case_input)
    if etid is None or comp is None:
        return ["FIX: input JSON could not be routed."]
    if tid != etid:
        return ["FIX: task_id does not match the input top-level key; re-check the routing table."]
    if not _strict_eq(actual, comp):
        return ["FIX: copy the raw input JSON verbatim between BEGIN_DOC and END_DOC without modifying any key or value."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: expected payload missing or invalid."]
    try:
        actual = _loads(output.strip())
    except ValueError:
        return ["FAIL: output is not valid JSON."]
    if not _strict_eq(actual, expected):
        return ["FAIL: output disagrees with expected result."]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if not phase:
        sys.stdout.write("FIX: specify runtime or grade phase.\n")
        return 1
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input", ""), output) if phase == "runtime" else check_grade(case, output)
    if issues:
        for ln in issues:
            sys.stdout.write(ln + "\n")
        return 1
    sys.stdout.write("PASS\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
