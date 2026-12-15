#!/usr/bin/env python3
"""Independent checker for Suite 25 (7 bounded numerical tasks)."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from typing import Any

KEY_TO_TASK = {
    "polyline_dist": "std-polyline-frechet-hausdorff",
    "polyline_codec": "std-polyline5-polyline6-codec",
    "tile_mercator": "std-slippy-xyz-tms-mercator",
    "pump_npsh": "std-pump-affinity-laws-npsh",
    "xfmr_fault": "std-transformer-kva-short-circuit",
    "rtd_pt100": "std-wheatstone-rtd-pt100-table",
    "water_lsi": "std-water-hardness-langelier-lsi",
}

R_EARTH = 6371008.7714
MERC = 20037508.342789244
CVD_A, CVD_B, CVD_C = 3.9083e-3, -5.775e-7, -4.183e-12


def _bad_const(tok: str) -> Any:
    raise ValueError(tok)


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(k)
        d[k] = v
    return d


def _loads(s: str) -> Any:
    return json.loads(s, parse_constant=_bad_const, object_pairs_hook=_no_dups)


def _fail(tid: str, st: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": st, "task_id": tid}


def _fnum(v: Any, lo: float | None = None, hi: float | None = None, gt: bool = False) -> float | None:
    if type(v) not in (int, float) or abs(v) > 1e15 or 0 < abs(v) < 1e-12:
        return None
    x = float(v)
    if not math.isfinite(x) or abs(x) > 1e15:
        return None
    if lo is not None and (x <= lo if gt else x < lo):
        return None
    if hi is not None and x > hi:
        return None
    return x


def _pt(v: Any) -> tuple[float, float] | None:
    if not isinstance(v, list) or len(v) != 2:
        return None
    x, y = _fnum(v[0]), _fnum(v[1])
    return (x, y) if x is not None and y is not None else None


def _hav(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    def unit(lat: float, lon: float) -> tuple[float, float, float]:
        return math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)
    p, q = unit(la1, lo1), unit(la2, lo2)
    return 2 * R_EARTH * math.atan2(math.dist(p, q), math.dist(p, tuple(-x for x in q)))


def _units(x: float, scale: int) -> int:
    mag = int(Fraction(str(abs(x))) * scale + Fraction(1, 2))
    return -mag if x < 0 else mag


def _enc_int(v: int) -> str:
    sv = ~(v << 1) if v < 0 else (v << 1)
    out = []
    while sv >= 0x20:
        out.append(chr((0x20 | (sv & 0x1F)) + 63))
        sv >>= 5
    out.append(chr(sv + 63))
    return "".join(out)


def _dec_poly(s: str, scale: int) -> list[list[float]] | None:
    i, n = 0, len(s)
    la = lo = 0
    pts: list[list[float]] = []
    while i < n:
        pr: list[int] = []
        for _ in range(2):
            res = sh = 0
            while True:
                if i >= n:
                    return None
                b = ord(s[i]) - 63
                i += 1
                if b < 0 or b > 63:
                    return None
                res |= (b & 0x1F) << sh
                sh += 5
                if sh > 35:
                    return None
                if b < 0x20:
                    if sh > 5 and b == 0:
                        return None
                    break
            pr.append(~(res >> 1) if (res & 1) else (res >> 1))
        la += pr[0]
        lo += pr[1]
        fla, flo = la / scale, lo / scale
        if not (-90.0 <= fla <= 90.0 and -180.0 <= flo <= 180.0):
            return None
        d = 5 if scale == 100000 else 6
        if len(pts) >= 256:
            return None
        pts.append([round(fla, d), round(flo, d)])
    return pts


def _cvd(t: float, r0: float) -> float:
    return r0 * (1.0 + CVD_A * t + CVD_B * t * t + (CVD_C * (t - 100.0) * (t ** 3) if t < 0.0 else 0.0))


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

    if key == "polyline_dist":
        mode = sp.get("mode", "planar")
        la, lb = sp.get("line_a"), sp.get("line_b")
        if (isinstance(la, list) and not la) or (isinstance(lb, list) and not lb):
            return _fail(tid, "needs_more_data", "EMPTY_POLYLINE")
        if mode not in ("planar", "geodesic") or not isinstance(la, list) or not isinstance(lb, list) or len(la) > 128 or len(lb) > 128:
            return _fail(tid, "invalid", "BAD_POLYLINE_SPEC")
        pa, pb = [_pt(p) for p in la], [_pt(p) for p in lb]
        if any(p is None for p in pa) or any(p is None for p in pb):
            return _fail(tid, "invalid", "BAD_POLYLINE_SPEC")
        pac: list[tuple[float, float]] = pa  # type: ignore[assignment]
        pbc: list[tuple[float, float]] = pb  # type: ignore[assignment]
        if mode == "geodesic":
            if any(not (-90.0 <= p[0] <= 90.0 and -180.0 <= p[1] <= 180.0) for p in pac + pbc):
                return _fail(tid, "invalid", "BAD_LATLON")
            fn = _hav
        else:
            fn = lambda u, v: math.hypot(u[0] - v[0], u[1] - v[1])
        m, n = len(pac), len(pbc)
        dm = [[fn(pac[i], pbc[j]) for j in range(n)] for i in range(m)]
        haus = max(max(min(dm[i][j] for j in range(n)) for i in range(m)), max(min(dm[i][j] for i in range(m)) for j in range(n)))
        dp = [[0.0] * n for _ in range(m)]
        dp[0][0] = dm[0][0]
        for i in range(1, m):
            dp[i][0] = max(dp[i - 1][0], dm[i][0])
        for j in range(1, n):
            dp[0][j] = max(dp[0][j - 1], dm[0][j])
        for i in range(1, m):
            for j in range(1, n):
                dp[i][j] = max(min(dp[i - 1][j], dp[i - 1][j - 1], dp[i][j - 1]), dm[i][j])
        return {"frechet": round(dp[m - 1][n - 1], 4), "hausdorff": round(haus, 4), "mode": mode, "status": "valid", "task_id": tid}

    if key == "polyline_codec":
        op = sp.get("op")
        prec = sp.get("precision", 5)
        if op not in ("encode", "decode") or type(prec) is not int or prec not in (5, 6):
            return _fail(tid, "invalid", "BAD_CODEC_SPEC")
        sc = 10 ** prec
        if op == "encode":
            pr = sp.get("points")
            if isinstance(pr, list) and not pr:
                return _fail(tid, "needs_more_data", "EMPTY_POINTS")
            if not isinstance(pr, list) or len(pr) > 256:
                return _fail(tid, "invalid", "BAD_POINTS")
            pla = plo = 0
            ch = []
            for p in pr:
                q = _pt(p)
                if q is None or not (-90.0 <= q[0] <= 90.0 and -180.0 <= q[1] <= 180.0):
                    return _fail(tid, "invalid", "BAD_LATLON")
                li, lj = _units(q[0], sc), _units(q[1], sc)
                ch.append(_enc_int(li - pla))
                ch.append(_enc_int(lj - plo))
                pla, plo = li, lj
            return {"encoded": "".join(ch), "op": "encode", "precision": prec, "status": "valid", "task_id": tid}
        enc = sp.get("encoded")
        if enc == "":
            return _fail(tid, "needs_more_data", "EMPTY_ENCODED")
        if type(enc) is not str or len(enc) > 4096:
            return _fail(tid, "invalid", "BAD_ENCODED")
        pts = _dec_poly(enc, sc)
        if not pts:
            return _fail(tid, "invalid", "BAD_ENCODED")
        return {"op": "decode", "points": pts, "precision": prec, "status": "valid", "task_id": tid}

    if key == "tile_mercator":
        sch = sp.get("scheme", "xyz")
        z, x, y = sp.get("z"), sp.get("x"), sp.get("y")
        if sch not in ("xyz", "tms") or type(z) is not int or type(x) is not int or type(y) is not int or not (0 <= z <= 22):
            return _fail(tid, "invalid", "BAD_TILE_SPEC")
        n = 1 << z
        if not (0 <= x < n and 0 <= y < n):
            return _fail(tid, "invalid", "TILE_OUT_OF_RANGE")
        xy = y if sch == "xyz" else (n - 1 - y)
        ty = (n - 1 - y) if sch == "xyz" else y
        tm = (2.0 * MERC) / n
        mnx, mxy = -MERC + x * tm, MERC - xy * tm
        w, e = x / n * 360.0 - 180.0, (x + 1) / n * 360.0 - 180.0
        no = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * xy / n))))
        so = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * (xy + 1) / n))))
        return {"epsg3857_bbox": [round(mnx, 3), round(mxy - tm, 3), round(mnx + tm, 3), round(mxy, 3)], "status": "valid", "task_id": tid, "tms_y": ty, "wgs84_bbox": [round(w, 6), round(so, 6), round(e, 6), round(no, 6)], "xyz_y": xy, "z": z}

    if key == "pump_npsh":
        vals = (
            _fnum(sp.get("rpm_1"), 0.0, 1e6, True), _fnum(sp.get("rpm_2"), 0.0, 1e6, True),
            _fnum(sp.get("flow_1"), 0.0, 1e9, True), _fnum(sp.get("head_1_m"), 0.0, 1e6, True),
            _fnum(sp.get("power_1_kw"), 0.0, 1e9, True), _fnum(sp.get("ha_m"), 0.0, 1e4),
            _fnum(sp.get("hz_m"), -1e3, 1e4), _fnum(sp.get("hf_m"), 0.0, 1e4),
            _fnum(sp.get("hvp_m"), 0.0, 1e4), _fnum(sp.get("npshr_m"), 0.0, 1e4),
        )
        if any(v is None for v in vals):
            return _fail(tid, "invalid", "BAD_PUMP_SPEC")
        n1, n2, q1, h1, p1, ha, hz, hf, hvp, nr = vals  # type: ignore[misc]
        r = n2 / n1
        ha, hz, hf, hvp, nr = (Fraction(str(v)) for v in (ha, hz, hf, hvp, nr))
        na = (ha + hz) - (hf + hvp)
        return {"cavitation_risk": na < nr, "flow_2": round(q1 * r, 4), "head_2_m": round(h1 * r * r, 4), "npsha_m": float(round(na, 4)), "npsh_margin_m": float(round(na - nr, 4)), "power_2_kw": round(p1 * r * r * r, 4), "status": "valid", "task_id": tid}

    if key == "xfmr_fault":
        ph = sp.get("phases")
        kva, vs, zp = _fnum(sp.get("kva"), 0.0, 1e7, True), _fnum(sp.get("secondary_volts"), 0.0, 1e6, True), _fnum(sp.get("impedance_pct"), 0.0, 100.0, True)
        if type(ph) is not int or ph not in (1, 3) or any(v is None for v in (kva, vs, zp)):
            return _fail(tid, "invalid", "BAD_XFMR_SPEC")
        fla = (kva * 1000.0) / (vs * (math.sqrt(3.0) if ph == 3 else 1.0))  # type: ignore[operator]
        return {"bolted_fault_a": round(fla / (zp / 100.0), 2), "fla_a": round(fla, 2), "phases": ph, "status": "valid", "task_id": tid}  # type: ignore[operator]

    if key == "rtd_pt100":
        op = sp.get("op")
        r0 = sp.get("r0_ohm", 100)
        if type(r0) not in (int, float) or r0 not in (100, 1000):
            return _fail(tid, "invalid", "BAD_RTD_SPEC")
        r0f = float(r0)
        if op == "temp_to_ohm":
            tc = _fnum(sp.get("temp_c"), -200.0, 850.0)
            if tc is None:
                return _fail(tid, "invalid", "TEMP_OUT_OF_RANGE")
            return {"ohm": round(_cvd(tc, r0f), 4), "op": op, "r0_ohm": int(r0f), "status": "valid", "task_id": tid}
        if op == "ohm_to_temp":
            lo_r, hi_r = _cvd(-200.0, r0f), _cvd(850.0, r0f)
            ohm = _fnum(sp.get("ohm"), min(lo_r, round(lo_r, 4)), max(hi_r, round(hi_r, 4)))
            if ohm is None:
                return _fail(tid, "invalid", "OHM_OUT_OF_RANGE")
            lo, hi = -200.0, 850.0
            for _ in range(80):
                md = 0.5 * (lo + hi)
                if _cvd(md, r0f) < ohm:
                    lo = md
                else:
                    hi = md
            return {"op": op, "r0_ohm": int(r0f), "status": "valid", "task_id": tid, "temp_c": round(0.5 * (lo + hi), 4)}
        return _fail(tid, "invalid", "BAD_RTD_SPEC")

    if key == "water_lsi":
        vals = (
            _fnum(sp.get("ph"), 0.0, 14.0), _fnum(sp.get("temp_c"), 0.0, 100.0),
            _fnum(sp.get("tds_mg_l"), 1.0, 1e5), _fnum(sp.get("ca_mg_l"), 0.1, 1e4),
            _fnum(sp.get("mg_mg_l", 0.0), 0.0, 1e4), _fnum(sp.get("alk_caco3_mg_l"), 0.1, 1e4),
        )
        if any(v is None for v in vals):
            return _fail(tid, "invalid", "BAD_WATER_SPEC")
        ph, tc, tds, ca, mg, alk = vals  # type: ignore[misc]
        cah = ca * 2.497
        th = cah + mg * 4.118
        phs = (9.3 + (math.log10(tds) - 1.0) / 10.0 - 13.12 * math.log10(tc + 273.15) + 34.55) - (math.log10(cah) - 0.4 + math.log10(alk))
        lsi = ph - phs
        tend = "scaling" if lsi > 0.1 else ("corrosive" if lsi < -0.1 else "balanced")
        return {"ca_hardness_caco3_mg_l": round(cah, 2), "lsi": round(lsi, 4), "ph_s": round(phs, 4), "status": "valid", "task_id": tid, "tendency": tend, "total_hardness_caco3_mg_l": round(th, 2)}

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
