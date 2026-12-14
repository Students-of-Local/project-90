#!/usr/bin/env python3
"""Independent checker for Suite 27 (8 engineering and geodesy calculations)."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from typing import Any

KEY_TO_TASK = {
    "enu_transform": "std-enu-local-tangent-transform",
    "gdt_pos": "std-gdt-true-position-bonus",
    "hx_lmtd": "std-heat-exchanger-lmtd-ntu",
    "manning_flow": "std-hydrology-manning-open-channel",
    "gum_uncert": "std-measurement-uncertainty-gum",
    "opamp_calc": "std-opamp-gain-noise-stability",
    "photometry": "std-photometry-lux-lumen-candela",
    "vincenty_geo": "std-geodesic-vincenty-dist-az",
}

A_W = 6378137.0
F_W = 1.0 / 298.257223563
B_W = A_W * (1.0 - F_W)
G0 = 9.80665
def _bad(tok: str) -> Any:
    raise ValueError(tok)


def _nd(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(k)
        d[k] = v
    return d


def _loads(s: str) -> Any:
    return json.loads(s, parse_constant=_bad, object_pairs_hook=_nd)


def _fail(tid: str, st: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": st, "task_id": tid}


def _fnum(v: Any, lo: float | None = None, hi: float | None = None, gt: bool = False) -> float | None:
    if type(v) not in (int, float) or abs(v) > 1e15 or 0 < abs(v) < 1e-12:
        return None
    f = float(v)
    if not math.isfinite(f) or abs(f) > 1e15:
        return None
    if lo is not None and (f <= lo if gt else f < lo):
        return None
    if hi is not None and f > hi:
        return None
    return f


def _v_inv(la1: float, lo1: float, la2: float, lo2: float) -> tuple[float, float, float] | None:
    if la1 == la2 and abs(la1) == 90:
        return 0.0, 0.0, 0.0
    if abs(la1 - la2) < 1e-12 and abs(math.remainder(lo1 - lo2, 360.0)) < 1e-12:
        return 0.0, 0.0, 0.0
    L = math.radians(math.remainder(lo2 - lo1, 360.0))
    u1, u2 = math.atan((1.0 - F_W) * math.tan(math.radians(la1))), math.atan((1.0 - F_W) * math.tan(math.radians(la2)))
    su1, cu1, su2, cu2 = math.sin(u1), math.cos(u1), math.sin(u2), math.cos(u2)
    lm = L
    for _ in range(200):
        sl, cl = math.sin(lm), math.cos(lm)
        ss = math.hypot(cu2 * sl, cu1 * su2 - su1 * cu2 * cl)
        if ss == 0.0:
            return 0.0, 0.0, 0.0
        cs = su1 * su2 + cu1 * cu2 * cl
        sg = math.atan2(ss, cs)
        sa = cu1 * cu2 * sl / ss
        c2a = 1.0 - sa * sa
        c2m = (cs - 2.0 * su1 * su2 / c2a) if c2a > 1e-15 else 0.0
        C = (F_W / 16.0) * c2a * (4.0 + F_W * (4.0 - 3.0 * c2a))
        ln = L + (1.0 - C) * F_W * sa * (sg + C * ss * (c2m + C * cs * (-1.0 + 2.0 * c2m * c2m)))
        if abs(ln - lm) < 1e-12:
            lm = ln; break
        lm = ln
    else:
        return None
    u2s = c2a * (A_W * A_W - B_W * B_W) / (B_W * B_W)
    A = 1.0 + (u2s / 16384.0) * (4096.0 + u2s * (-768.0 + u2s * (320.0 - 175.0 * u2s)))
    B = (u2s / 1024.0) * (256.0 + u2s * (-128.0 + u2s * (74.0 - 47.0 * u2s)))
    ds = B * ss * (c2m + 0.25 * B * (cs * (-1.0 + 2.0 * c2m * c2m) - (B / 6.0) * c2m * (-3.0 + 4.0 * ss * ss) * (-3.0 + 4.0 * c2m * c2m)))
    s = B_W * A * (sg - ds)
    az1 = math.degrees(math.atan2(cu2 * math.sin(lm), cu1 * su2 - su1 * cu2 * math.cos(lm))) % 360.0
    az2 = (math.degrees(math.atan2(cu1 * math.sin(lm), -su1 * cu2 + cu1 * su2 * math.cos(lm))) + 180.0) % 360.0
    return s, az1, az2


def _v_dir(la1: float, lo1: float, az1: float, s: float) -> tuple[float, float, float]:
    p1, l1, a1 = math.radians(la1), math.radians(lo1), math.radians(az1)
    u1 = math.atan((1.0 - F_W) * math.tan(p1))
    su1, cu1, sa1, ca1 = math.sin(u1), math.cos(u1), math.sin(a1), math.cos(a1)
    sg1 = math.atan2(math.tan(u1), ca1)
    sa = cu1 * sa1
    c2a = 1.0 - sa * sa
    u2s = c2a * (A_W * A_W - B_W * B_W) / (B_W * B_W)
    A = 1.0 + (u2s / 16384.0) * (4096.0 + u2s * (-768.0 + u2s * (320.0 - 175.0 * u2s)))
    B = (u2s / 1024.0) * (256.0 + u2s * (-128.0 + u2s * (74.0 - 47.0 * u2s)))
    sg = s / (B_W * A)
    for _ in range(100):
        c2m, ss, cs = math.cos(2.0 * sg1 + sg), math.sin(sg), math.cos(sg)
        ds = B * ss * (c2m + 0.25 * B * (cs * (-1.0 + 2.0 * c2m * c2m) - (B / 6.0) * c2m * (-3.0 + 4.0 * ss * ss) * (-3.0 + 4.0 * c2m * c2m)))
        sn = s / (B_W * A) + ds
        if abs(sn - sg) < 1e-12:
            sg = sn; break
        sg = sn
    ss, cs, c2m = math.sin(sg), math.cos(sg), math.cos(2.0 * sg1 + sg)
    la2 = math.atan2(su1 * cs + cu1 * ss * ca1, (1.0 - F_W) * math.hypot(sa, su1 * ss - cu1 * cs * ca1))
    lm = math.atan2(ss * sa1, cu1 * cs - su1 * ss * ca1)
    C = (F_W / 16.0) * c2a * (4.0 + F_W * (4.0 - 3.0 * c2a))
    L = lm - (1.0 - C) * F_W * sa * (sg + C * ss * (c2m + C * cs * (-1.0 + 2.0 * c2m * c2m)))
    lo2 = math.remainder(math.degrees(l1 + L), 360.0)
    if lo2 == -180.0:
        lo2 = 180.0
    baz = (math.degrees(math.atan2(sa, -su1 * ss + cu1 * cs * ca1)) + 180.0) % 360.0
    return math.degrees(la2), lo2, baz


def _recompute(raw_input: str) -> dict[str, Any]:
    root = _loads(raw_input)
    if not isinstance(root, dict) or len(root) != 1:
        raise ValueError("one key expected")
    key = next(iter(root))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        raise ValueError("unknown key")
    sp = root[key]
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")

    if key == "enu_transform":
        vs = (_fnum(sp.get("origin_lat"), -90.0, 90.0), _fnum(sp.get("origin_lon"), -180.0, 180.0), _fnum(sp.get("dx_m"), -1e9, 1e9), _fnum(sp.get("dy_m"), -1e9, 1e9), _fnum(sp.get("dz_m"), -1e9, 1e9))
        if any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_ENU_SPEC")
        la0, lo0, dx, dy, dz = vs  # type: ignore[misc]
        p, l = math.radians(la0), math.radians(lo0)
        sp_, cp_, sl, cl = math.sin(p), math.cos(p), math.sin(l), math.cos(l)
        e, n, u = -sl * dx + cl * dy, -sp_ * cl * dx - sp_ * sl * dy + cp_ * dz, cp_ * cl * dx + cp_ * sl * dy + sp_ * dz
        h = math.hypot(e, n)
        r = math.hypot(h, u)
        return {"azimuth_deg": round((math.degrees(math.atan2(e, n)) % 360.0) if h > max(1e-12, 4 * math.ulp(r)) else 0.0, 4) % 360.0, "east_m": round(e, 4), "elevation_deg": round(math.degrees(math.atan2(u, h)) if r > 0.0 else 0.0, 4), "north_m": round(n, 4), "slant_range_m": round(r, 4), "status": "valid", "task_id": tid, "up_m": round(u, 4)}

    if key == "gdt_pos":
        vs = (_fnum(sp.get("dx"), -1e6, 1e6), _fnum(sp.get("dy"), -1e6, 1e6), _fnum(sp.get("stated_tol"), 0.0, 1e6), _fnum(sp.get("mmc_size"), 0.0, 1e6, True), _fnum(sp.get("lmc_size"), 0.0, 1e6, True), _fnum(sp.get("measured_size"), 0.0, 1e6, True))
        mod, ft = sp.get("modifier", "RFS"), sp.get("feature_type", "hole")
        if any(x is None for x in vs) or mod not in ("RFS", "MMC", "LMC") or ft not in ("hole", "shaft"):
            return _fail(tid, "invalid", "BAD_GDT_SPEC")
        dx, dy, tol, mmc, lmc, ms = vs  # type: ignore[misc]
        if (ft == "hole" and not (mmc < lmc)) or (ft == "shaft" and not (mmc > lmc)):
            return _fail(tid, "invalid", "BAD_SIZE_LIMITS")
        if not (min(mmc, lmc) <= ms <= max(mmc, lmc)):
            return _fail(tid, "invalid", "MEASURED_OUT_OF_SIZE_LIMITS")
        tp = 2.0 * math.hypot(dx, dy)
        if mod == "RFS":
            bn, vc = 0.0, None
        elif mod == "MMC":
            bn, vc = abs(ms - mmc), round((mmc - tol) if ft == "hole" else (mmc + tol), 6)
        else:
            bn, vc = abs(ms - lmc), round((lmc + tol) if ft == "hole" else (lmc - tol), 6)
        a, b, t, actual, hi, lo = (Fraction(str(v)) for v in (dx, dy, tol, ms, mmc, lmc))
        if mod == "MMC":
            t += abs(actual - hi)
        if mod == "LMC":
            t += abs(actual - lo)
        within = a*a + b*b <= (t / 2)**2
        al = float(t)
        mg = float(t*t - 4*(a*a + b*b)) / (al + tp) if al + tp else 0.0
        return {"allowed_tol": round(al, 6), "bonus_tol": round(bn, 6), "margin": round(mg, 6) or mg, "passed": within, "status": "valid", "task_id": tid, "true_position": round(tp, 6), "virtual_condition": vc}

    if key == "hx_lmtd":
        fl = sp.get("flow", "counterflow")
        vs = (_fnum(sp.get("th_in_c"), -200.0, 2000.0), _fnum(sp.get("th_out_c"), -200.0, 2000.0), _fnum(sp.get("tc_in_c"), -200.0, 2000.0), _fnum(sp.get("tc_out_c"), -200.0, 2000.0), _fnum(sp.get("c_hot_w_k"), 0.0, 1e12, True), _fnum(sp.get("c_cold_w_k"), 0.0, 1e12, True))
        if fl not in ("counterflow", "parallel") or any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_HX_SPEC")
        thi, tho, tci, tco, ch, cc = vs  # type: ignore[misc]
        if not (thi > tho and tco > tci):
            return _fail(tid, "invalid", "TEMP_DIRECTION_INVALID")
        d1, d2 = (thi - tco, tho - tci) if fl == "counterflow" else (thi - tci, tho - tco)
        if d1 <= 0.0 or d2 <= 0.0:
            return _fail(tid, "invalid", "TEMP_CROSS_VIOLATION")
        qh, qc = ch * (thi - tho), cc * (tco - tci)
        if abs(qh - qc) > 1e-4 * max(qh, qc):
            return _fail(tid, "invalid", "ENERGY_IMBALANCE")
        qw = 0.5 * (qh + qc)
        lm = d1 if d1 == d2 else abs(d1 - d2) / math.log1p(abs(d1 - d2) / min(d1, d2))
        cmn, cmx = min(ch, cc), max(ch, cc)
        ua = qw / lm
        return {"c_max_w_k": round(cmx, 4), "c_min_w_k": round(cmn, 4), "duty_w": round(qw, 4), "effectiveness": round(qw / (cmn * (thi - tci)), 6), "flow": fl, "lmtd_k": round(lm, 4), "ntu": round(ua / cmn, 6), "status": "valid", "task_id": tid, "ua_w_k": round(ua, 4)}

    if key == "manning_flow":
        vs = (_fnum(sp.get("bottom_width_m"), 0.0, 1e4), _fnum(sp.get("side_slope_z", 0.0), 0.0, 100.0), _fnum(sp.get("depth_m"), 0.0, 1e3, True), _fnum(sp.get("slope_m_per_m"), 0.0, 1.0, True), _fnum(sp.get("manning_n"), 0.005, 0.5))
        if any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_CHANNEL_SPEC")
        b, z, y, S, n = vs  # type: ignore[misc]
        if b == 0.0 and z == 0.0:
            return _fail(tid, "invalid", "BAD_CHANNEL_SPEC")
        ar = (b + z * y) * y
        wp = b + 2.0 * y * math.sqrt(1.0 + z * z)
        rh = ar / wp
        vel = (1.0 / n) * (rh ** (2.0 / 3.0)) * math.sqrt(S)
        fr = vel / math.sqrt(G0 * (ar / (b + 2.0 * z * y)))
        reg = "subcritical" if fr < 1.0 - 1e-9 else ("supercritical" if fr > 1.0 + 1e-9 else "critical")
        return {"area_m2": round(ar, 6), "discharge_m3_s": round(ar * vel, 6), "froude": round(fr, 6), "hydraulic_radius_m": round(rh, 6), "regime": reg, "status": "valid", "task_id": tid, "velocity_m_s": round(vel, 6), "wetted_perimeter_m": round(wp, 6)}

    if key == "gum_uncert":
        sm, tb = sp.get("type_a_samples", []), sp.get("type_b_components", [])
        sa, kf = _fnum(sp.get("type_a_sensitivity", 1.0), -1e9, 1e9), _fnum(sp.get("k_factor", 2.0), 0.1, 10.0)
        if not isinstance(sm, list) or not isinstance(tb, list) or sa is None or kf is None:
            return _fail(tid, "invalid", "BAD_GUM_SPEC")
        if not sm and not tb:
            return _fail(tid, "needs_more_data", "NO_UNCERTAINTY_SOURCES")
        if len(sm) == 1:
            return _fail(tid, "needs_more_data", "NEED_2_SAMPLES")
        if len(sm) > 2000 or len(tb) > 128:
            return _fail(tid, "invalid", "BAD_GUM_SPEC")
        ua = 0.0
        if sm:
            xs = [_fnum(v) for v in sm]
            if any(v is None for v in xs):
                return _fail(tid, "invalid", "BAD_SAMPLE")
            xf: list[float] = xs  # type: ignore[assignment]
            base = xf[0]
            xf = [v - base for v in xf]
            m = math.fsum(xf) / len(xf)
            ua = math.sqrt(math.fsum((v - m) ** 2 for v in xf) / (len(xf) - 1)) / math.sqrt(len(xf))
        vb = 0.0
        for c in tb:
            if not isinstance(c, dict):
                return _fail(tid, "invalid", "BAD_TYPE_B")
            hw, ds, ci = _fnum(c.get("half_width"), 0.0, 1e12), c.get("dist"), _fnum(c.get("sensitivity", 1.0), -1e9, 1e9)
            if hw is None or ci is None or ds not in ("rectangular", "triangular", "normal"):
                return _fail(tid, "invalid", "BAD_TYPE_B")
            dv = math.sqrt(3.0) if ds == "rectangular" else (math.sqrt(6.0) if ds == "triangular" else _fnum(c.get("divisor", 2.0), 0.1, 10.0))
            if dv is None:
                return _fail(tid, "invalid", "BAD_TYPE_B")
            vb += (ci * (hw / dv)) ** 2
        uc = math.sqrt((sa * ua) ** 2 + vb)
        return {"combined_u_c": round(uc, 6), "expanded_u": round(kf * uc, 6), "k_factor": kf, "status": "valid", "task_id": tid, "type_a_u": round(ua, 6), "type_b_u": round(math.sqrt(vb), 6)}

    if key == "opamp_calc":
        tp = sp.get("topology")
        vs = (_fnum(sp.get("r1_ohm"), 0.0, 1e12, True), _fnum(sp.get("r2_ohm"), 0.0, 1e12, True), _fnum(sp.get("tol_pct"), 0.0, 20.0, True), _fnum(sp.get("cmrr_db", 80.0), 0.0, 200.0))
        if tp not in ("noninverting", "inverting") or any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_OPAMP_SPEC")
        r1, r2, tol, cm = vs  # type: ignore[misc]
        t = tol / 100.0
        if tp == "noninverting":
            gn, gl, gh, zi = 1.0 + r2 / r1, 1.0 + (r2 * (1.0 - t)) / (r1 * (1.0 + t)), 1.0 + (r2 * (1.0 + t)) / (r1 * (1.0 - t)), "high_z"
        else:
            gn, gl, gh, zi = -r2 / r1, -(r2 * (1.0 + t)) / (r1 * (1.0 - t)), -(r2 * (1.0 - t)) / (r1 * (1.0 + t)), round(r1, 4)
        return {"cmrr_diff_error": round(10.0 ** (-cm / 20.0), 8), "gain_max": round(gh, 6), "gain_min": round(gl, 6), "ideal_gain": round(gn, 6), "input_impedance_ohm": zi, "status": "valid", "task_id": tid, "topology": tp}

    if key == "photometry":
        vs = (_fnum(sp.get("lumens"), 0.0, 1e12, True), _fnum(sp.get("beam_angle_deg"), 0.0, 360.0, True), _fnum(sp.get("distance_m"), 0.0, 1e6, True), _fnum(sp.get("reflectance", 0.5), 0.0, 1.0))
        if any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_PHOTOMETRY_SPEC")
        lm, bm, ds, rf = vs  # type: ignore[misc]
        sr = 4.0 * math.pi * math.sin(math.radians(bm) / 4.0) ** 2
        cd = lm / sr
        lx = cd / (ds * ds)
        return {"candela": round(cd, 4), "diffuse_luminance_cd_m2": round(rf * lx / math.pi, 4), "illuminance_fc": round(lx / 10.763910416709722, 4), "illuminance_lux": round(lx, 4), "solid_angle_sr": round(sr, 6) or sr, "status": "valid", "task_id": tid}

    if key == "vincenty_geo":
        op = sp.get("op")
        la1, lo1 = _fnum(sp.get("lat1"), -90.0, 90.0), _fnum(sp.get("lon1"), -180.0, 180.0)
        if op == "inverse":
            la2, lo2 = _fnum(sp.get("lat2"), -90.0, 90.0), _fnum(sp.get("lon2"), -180.0, 180.0)
            if any(x is None for x in (la1, lo1, la2, lo2)):
                return _fail(tid, "invalid", "BAD_VINCENTY_SPEC")
            rs = _v_inv(la1, lo1, la2, lo2)  # type: ignore[arg-type]
            if rs is None:
                return _fail(tid, "invalid", "ANTIPODAL_NO_CONVERGENCE")
            return {"back_azimuth_deg": round(rs[2], 4) % 360.0, "distance_m": round(rs[0], 3), "forward_azimuth_deg": round(rs[1], 4) % 360.0, "op": op, "status": "valid", "task_id": tid}
        if op == "direct":
            az, ds = _fnum(sp.get("azimuth_deg"), -360.0, 360.0), _fnum(sp.get("distance_m"), 0.0, 1.99e7)
            if any(x is None for x in (la1, lo1, az, ds)):
                return _fail(tid, "invalid", "BAD_VINCENTY_SPEC")
            r = (la1, lo1, 0.0) if ds == 0 else _v_dir(la1, lo1, az, ds)  # type: ignore[arg-type]
            return {"back_azimuth_deg": round(r[2], 4) % 360.0, "lat2": round(r[0], 6), "lon2": round(r[1], 6), "op": op, "status": "valid", "task_id": tid}
        return _fail(tid, "invalid", "BAD_VINCENTY_SPEC")

    raise ValueError("unhandled")


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def check_output(phase: str, case: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        actual = _loads(output_text)
    except ValueError:
        return False, "FIX: output must be a single valid JSON object."
    if not isinstance(actual, dict):
        return False, "FIX: output must be a JSON object."

    if phase == "runtime":
        try:
            ref = _recompute(case["input"])
        except Exception:
            return False, "FIX: unable to verify input payload."
        if not _eq(actual, ref):
            return False, "FIX: rendered result does not match the input payload; verify task_id and copy the input JSON verbatim."
        return True, "PASS"

    if phase == "grade":
        expected = case.get("expected")
        if not isinstance(expected, dict):
            return False, "FIX: missing expected grade reference."
        if not _eq(actual, expected):
            return False, "FIX: graded output does not match expected result."
        try:
            ref = _recompute(case["input"])
        except Exception:
            return False, "FIX: unable to verify input payload."
        if not _eq(actual, ref):
            return False, "FIX: graded output disagrees with deterministic verification."
        return True, "PASS"

    return False, "FIX: unsupported verification phase."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    ok, msg = check_output(args.phase, case, out)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
