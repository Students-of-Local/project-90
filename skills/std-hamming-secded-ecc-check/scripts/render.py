#!/usr/bin/env python3
"""Deterministic renderer for Engineering, Physics, Aerospace, DSP, and Clinical/Procurement ID Suite (16 standards)."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN
import json
import math
import re
import sys
from typing import Any

TASKS = (
    "std-hamming-secded-ecc-check",
    "std-fixed-point-qformat-convert",
    "std-signal-fft-bin-nyquist-calc",
    "std-pcb-microstrip-impedance-calc",
    "std-conduction-convection-rvalue",
    "std-elevation-pressure-baro-calc",
    "std-heat-index-wind-chill-calc",
    "std-orbital-kepler-vis-viva-calc",
    "std-rocket-tsiolkovsky-isp-calc",
    "std-radioactive-decay-activity-calc",
    "std-ph-henderson-hasselbalch-calc",
    "std-reliability-mtbf-weibull-calc",
    "std-si-prefix-unit-parse",
    "std-scientific-eng-num-normalize",
    "std-excel-serial-date-convert",
    "std-percentage-ratio-normalize",
)
TASK_SET = frozenset(TASKS)
G0 = 9.80665
N_AVOGADRO = 6.02214076e23
PS_PER_INCH_VAC = (25.4e-3 / 299792458.0) * 1e12


def _deny(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _nd(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate JSON key {k!r}")
        out[k] = v
    return out


def _sloads(raw: str) -> Any:
    return json.loads(raw, parse_constant=_deny, object_pairs_hook=_nd)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _r(val: float | None, ndigits: int = 6) -> float | None:
    if val is None:
        return None
    out = round(float(val), ndigits)
    return 0.0 if out == 0.0 else out


def _dec_str(d: Decimal) -> str:
    n = d.normalize()
    s = format(n, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _detect(raw: str) -> str | None:
    s = raw.strip()
    if not s:
        return None
    if s.startswith("{"):
        try:
            d = _sloads(s)
        except Exception:
            return None
        if not isinstance(d, dict):
            return None
        ks = set(d.keys())
        if "hamming_mode" in ks:
            return "std-hamming-secded-ecc-check"
        if "q_m" in ks or "q_n" in ks:
            return "std-fixed-point-qformat-convert"
        if "sample_rate_hz" in ks or "fft_size" in ks:
            return "std-signal-fft-bin-nyquist-calc"
        if "pcb_type" in ks:
            return "std-pcb-microstrip-impedance-calc"
        if "geometry" in ks:
            return "std-conduction-convection-rvalue"
        if "altimeter_inhg" in ks or "field_elev_ft" in ks:
            return "std-elevation-pressure-baro-calc"
        if "temp_f" in ks:
            return "std-heat-index-wind-chill-calc"
        if "mu_km3_s2" in ks:
            return "std-orbital-kepler-vis-viva-calc"
        if "stages" in ks:
            return "std-rocket-tsiolkovsky-isp-calc"
        if "half_life_s" in ks:
            return "std-radioactive-decay-activity-calc"
        if "pka" in ks:
            return "std-ph-henderson-hasselbalch-calc"
        if "total_time_h" in ks or "weibull_beta" in ks:
            return "std-reliability-mtbf-weibull-calc"
        if "si_units" in ks:
            return "std-si-prefix-unit-parse"
        if "num_strings" in ks:
            return "std-scientific-eng-num-normalize"
        if "excel_epoch" in ks:
            return "std-excel-serial-date-convert"
        if "rates" in ks:
            return "std-percentage-ratio-normalize"
        return None
    return None


# ---- 16 exact engineering/physics/clinical-ID evaluators ----

def _is_pow2(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def _t_hamming(raw: str) -> dict[str, Any]:
    tid = "std-hamming-secded-ecc-check"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    mode = d.get("hamming_mode")
    if mode is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_MODE"}
    if mode == "encode":
        bits = d.get("data_bits")
        if bits is None or bits == "":
            return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DATA_BITS"}
        if not isinstance(bits, str) or not re.fullmatch(r"[01]{1,128}", bits):
            return {"task_id": tid, "status": "invalid", "error": "INVALID_BIT_STRING"}
        m = len(bits)
        r = 1
        while (1 << r) < m + r + 1:
            r += 1
        n = m + r
        cw = [0] * (n + 1)
        di = 0
        for pos in range(1, n + 1):
            if not _is_pow2(pos):
                cw[pos] = int(bits[di])
                di += 1
        for k in range(r):
            ppos = 1 << k
            val = 0
            for pos in range(1, n + 1):
                if pos != ppos and (pos & ppos):
                    val ^= cw[pos]
            cw[ppos] = val
        cw[0] = sum(cw[1:]) & 1
        return {
            "task_id": tid, "status": "valid", "mode": "encode",
            "data_bits": bits, "parity_bits": r + 1, "codeword_len": n + 1,
            "codeword": "".join(str(b) for b in cw),
        }
    if mode == "decode":
        cws = d.get("codeword")
        if cws is None or cws == "":
            return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_CODEWORD"}
        if not isinstance(cws, str) or not re.fullmatch(r"[01]{4,256}", cws):
            return {"task_id": tid, "status": "invalid", "error": "INVALID_CODEWORD"}
        cw = [int(ch) for ch in cws]
        n = len(cw) - 1
        if _is_pow2(n):
            return {"task_id": tid, "status": "invalid", "error": "INVALID_CODEWORD_LENGTH"}
        syndrome = 0
        for pos in range(1, n + 1):
            if cw[pos]:
                syndrome ^= pos
        overall = sum(cw) & 1
        if syndrome == 0 and overall == 0:
            err_class = "no_error"
            flipped = None
            fixed = cw[:]
        elif syndrome == 0 and overall == 1:
            err_class = "single_bit_overall_parity"
            flipped = 0
            fixed = cw[:]
            fixed[0] ^= 1
        elif syndrome != 0 and overall == 1:
            if syndrome <= n:
                err_class = "single_bit_corrected"
                flipped = syndrome
                fixed = cw[:]
                fixed[syndrome] ^= 1
            else:
                err_class = "uncorrectable_multi_bit"
                flipped = None
                fixed = None
        else:
            err_class = "double_bit_error"
            flipped = None
            fixed = None
        data_out = None if fixed is None else "".join(str(fixed[p]) for p in range(1, n + 1) if not _is_pow2(p))
        return {
            "task_id": tid, "status": "valid", "mode": "decode",
            "syndrome": syndrome, "overall_parity": overall,
            "error_class": err_class, "flipped_bit_index": flipped,
            "corrected_codeword": None if fixed is None else "".join(str(b) for b in fixed),
            "corrected_data": data_out,
        }
    return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_HAMMING_MODE"}


def _t_qformat(raw: str) -> dict[str, Any]:
    tid = "std-fixed-point-qformat-convert"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    qm, qn = d.get("q_m"), d.get("q_n")
    signed = d.get("signed", True)
    mode = d.get("mode", "saturate")
    if qm is None or qn is None or (d.get("value") is None and d.get("raw_int") is None):
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_QFORMAT_FIELDS"}
    if d.get("value") is not None and d.get("raw_int") is not None:
        return {"task_id": tid, "status": "invalid", "error": "AMBIGUOUS_QFORMAT_INPUT"}
    if not _is_int(qm) or not _is_int(qn) or not isinstance(signed, bool) or mode not in ("saturate", "wrap"):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_QFORMAT_SPEC"}
    if qm < (1 if signed else 0) or qn < 0 or qm + qn < 1 or qm + qn > 64:
        return {"task_id": tid, "status": "invalid", "error": "BIT_WIDTH_OUT_OF_RANGE"}
    bits = qm + qn
    min_i = -(1 << (bits - 1)) if signed else 0
    max_i = ((1 << (bits - 1)) - 1) if signed else ((1 << bits) - 1)
    scale = Decimal(1 << qn)
    ulp = Decimal(1) / scale
    min_r, max_r = Decimal(min_i) / scale, Decimal(max_i) / scale
    if d.get("value") is not None:
        val = d["value"]
        if not _is_num(val):
            return {"task_id": tid, "status": "invalid", "error": "NON_NUMERIC_VALUE"}
        dv = Decimal(str(val))
        scaled = int((dv * scale).to_integral_value(rounding=ROUND_HALF_EVEN))
        overflowed = scaled < min_i or scaled > max_i
        if mode == "saturate":
            qint = max(min_i, min(max_i, scaled))
        else:
            mod = 1 << bits
            w = scaled % mod
            qint = (w - mod) if (signed and w >= (1 << (bits - 1))) else w
        qval = Decimal(qint) / scale
        qerr = qval - dv
        return {
            "task_id": tid, "status": "valid", "direction": "real_to_fixed",
            "total_bits": bits, "signed": signed, "mode": mode,
            "raw_int": qint, "quantized_value": _dec_str(qval),
            "quantization_error": _dec_str(qerr), "overflowed": overflowed,
            "ulp": _dec_str(ulp), "range": [_dec_str(min_r), _dec_str(max_r)],
        }
    ri = d["raw_int"]
    if not _is_int(ri) or ri < min_i or ri > max_i:
        return {"task_id": tid, "status": "invalid", "error": "RAW_INT_OUT_OF_RANGE"}
    qval = Decimal(ri) / scale
    return {
        "task_id": tid, "status": "valid", "direction": "fixed_to_real",
        "total_bits": bits, "signed": signed, "mode": mode,
        "raw_int": ri, "real_value": _dec_str(qval),
        "ulp": _dec_str(ulp), "range": [_dec_str(min_r), _dec_str(max_r)],
    }


def _t_fft(raw: str) -> dict[str, Any]:
    tid = "std-signal-fft-bin-nyquist-calc"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    fs, nfft = d.get("sample_rate_hz"), d.get("fft_size")
    win = d.get("window", "hann")
    tones = d.get("tones_hz", [])
    if fs is None or nfft is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_FFT_PARAMS"}
    if not _is_num(fs) or float(fs) <= 0.0 or not _is_int(nfft) or nfft < 4 or nfft > 1048576:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_FS_OR_N"}
    if win not in ("rectangular", "hann", "hamming", "blackman"):
        return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_WINDOW"}
    if not isinstance(tones, list) or not all(_is_num(f) and float(f) >= 0.0 for f in tones):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_TONES"}
    fsf = float(fs)
    df = fsf / nfft
    nyq = 0.5 * fsf
    if nfft <= 4096:
        if win == "rectangular":
            ws = [1.0] * nfft
        elif win == "hann":
            ws = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / nfft) for i in range(nfft)]
        elif win == "hamming":
            ws = [0.54 - 0.46 * math.cos(2.0 * math.pi * i / nfft) for i in range(nfft)]
        else:
            ws = [0.42 - 0.5 * math.cos(2.0 * math.pi * i / nfft) + 0.08 * math.cos(4.0 * math.pi * i / nfft) for i in range(nfft)]
        sw = sum(ws)
        sw2 = sum(w * w for w in ws)
        cg = sw / nfft
        enbw = nfft * sw2 / (sw * sw)
    else:
        if win == "rectangular":
            cg, enbw = 1.0, 1.0
        elif win == "hann":
            cg, enbw = 0.5, 1.5
        elif win == "hamming":
            cg, enbw = 0.54, (0.54 ** 2 + 0.5 * (0.46 ** 2)) / (0.54 ** 2)
        else:
            cg, enbw = 0.42, (0.42 ** 2 + 0.5 * (0.5 ** 2) + 0.5 * (0.08 ** 2)) / (0.42 ** 2)
    tone_rows = []
    for tf in tones:
        f = float(tf)
        rem = f % fsf
        folded = fsf - rem if rem > nyq else rem
        eb = folded / df
        tone_rows.append({
            "freq_hz": _r(f, 4),
            "aliased": f > nyq,
            "folded_freq_hz": _r(folded, 4),
            "exact_bin": _r(eb, 4),
            "nearest_bin": int(round(eb)),
        })
    return {
        "task_id": tid, "status": "valid", "sample_rate_hz": _r(fsf, 4),
        "fft_size": nfft, "bin_resolution_hz": _r(df), "nyquist_hz": _r(nyq, 4),
        "window": win, "coherent_gain": _r(cg), "enbw_bins": _r(enbw),
        "enbw_hz": _r(enbw * df), "tones": tone_rows,
    }


def _t_pcb(raw: str) -> dict[str, Any]:
    tid = "std-pcb-microstrip-impedance-calc"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    ptype = d.get("pcb_type")
    w, h, t, er = d.get("w_mm"), d.get("h_mm"), d.get("t_mm", 0.035), d.get("er")
    if ptype is None or w is None or h is None or er is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_PCB_PARAMS"}
    if ptype not in ("microstrip", "stripline"):
        return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_PCB_TYPE"}
    if not all(_is_num(v) for v in (w, h, t, er)):
        return {"task_id": tid, "status": "invalid", "error": "NON_NUMERIC_PCB_PARAM"}
    wf, hf, tf, erf = float(w), float(h), float(t), float(er)
    if wf <= 0.0 or hf <= 0.0 or tf < 0.0 or erf < 1.0:
        return {"task_id": tid, "status": "invalid", "error": "OUT_OF_RANGE_PCB_PARAM"}
    if ptype == "microstrip":
        # IPC-2141 / Wheeler surface microstrip
        u = wf / hf
        e_eff = 0.5 * (erf + 1.0) + 0.5 * (erf - 1.0) * ((1.0 + 12.0 / u) ** -0.5 + (0.04 * (1.0 - u) ** 2 if u < 1.0 else 0.0))
        if u <= 1.0:
            z0 = (60.0 / math.sqrt(e_eff)) * math.log(8.0 / u + 0.25 * u)
        else:
            z0 = (120.0 * math.pi / math.sqrt(e_eff)) / (u + 1.393 + 0.667 * math.log(u + 1.444))
        delay = PS_PER_INCH_VAC * math.sqrt(e_eff)
        return {"task_id": tid, "status": "valid", "pcb_type": "microstrip", "e_eff": _r(e_eff), "z0_ohm": _r(z0, 4), "prop_delay_ps_in": _r(delay, 4)}
    # Symmetric stripline (h_mm = plane-to-plane dielectric height b)
    if hf <= tf:
        return {"task_id": tid, "status": "invalid", "error": "STRIPLINE_HEIGHT_LE_THICKNESS"}
    arg = 4.0 * hf / (0.67 * math.pi * (0.8 * wf + tf))
    if arg <= 1.0:
        return {"task_id": tid, "status": "invalid", "error": "STRIPLINE_GEOMETRY_OUT_OF_DOMAIN"}
    e_eff = erf
    z0 = (60.0 / math.sqrt(erf)) * math.log(arg)
    delay = PS_PER_INCH_VAC * math.sqrt(e_eff)
    return {"task_id": tid, "status": "valid", "pcb_type": "stripline", "e_eff": _r(e_eff), "z0_ohm": _r(z0, 4), "prop_delay_ps_in": _r(delay, 4)}


def _t_rvalue(raw: str) -> dict[str, Any]:
    tid = "std-conduction-convection-rvalue"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    geom = d.get("geometry")
    t_in, t_out, h_in, h_out, layers = d.get("t_in_c"), d.get("t_out_c"), d.get("h_in"), d.get("h_out"), d.get("layers")
    if geom is None or t_in is None or t_out is None or layers is None or (isinstance(layers, list) and not layers):
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_THERMAL_INPUT"}
    if geom not in ("planar", "cylindrical") or not isinstance(layers, list):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_GEOMETRY"}
    if not (_is_num(t_in) and _is_num(t_out)):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_TEMPS"}
    if (h_in is not None and (not _is_num(h_in) or float(h_in) <= 0.0)) or (h_out is not None and (not _is_num(h_out) or float(h_out) <= 0.0)):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_CONVECTION_H"}
    parsed_layers: list[tuple[float, float]] = []
    for ly in layers:
        if not isinstance(ly, list) or len(ly) != 2 or not (_is_num(ly[0]) and _is_num(ly[1])) or float(ly[0]) <= 0.0 or float(ly[1]) <= 0.0:
            return {"task_id": tid, "status": "invalid", "error": "INVALID_LAYER"}
        parsed_layers.append((float(ly[0]), float(ly[1])))
    tin_f, tout_f = float(t_in), float(t_out)
    rs: list[float] = []
    if geom == "planar":
        if h_in is not None:
            rs.append(1.0 / float(h_in))
        for thick, k in parsed_layers:
            rs.append(thick / k)
        if h_out is not None:
            rs.append(1.0 / float(h_out))
    else:
        r0 = d.get("r_inner_m")
        if r0 is None:
            return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_INNER_RADIUS"}
        if not _is_num(r0) or float(r0) <= 0.0:
            return {"task_id": tid, "status": "invalid", "error": "INVALID_INNER_RADIUS"}
        rad = float(r0)
        if h_in is not None:
            rs.append(1.0 / (2.0 * math.pi * rad * float(h_in)))
        for thick, k in parsed_layers:
            rad_next = rad + thick
            rs.append(math.log(rad_next / rad) / (2.0 * math.pi * k))
            rad = rad_next
        if h_out is not None:
            rs.append(1.0 / (2.0 * math.pi * rad * float(h_out)))
    r_tot = sum(rs)
    q = (tin_f - tout_f) / r_tot
    temps = [tin_f]
    cur = tin_f
    for rv in rs:
        cur -= q * rv
        temps.append(cur)
    return {
        "task_id": tid, "status": "valid", "geometry": geom,
        "r_components": [_r(x) for x in rs], "r_total": _r(r_tot),
        "heat_flux": _r(q, 4), "interface_temps_c": [_r(t, 4) for t in temps],
    }


def _t_baro(raw: str) -> dict[str, Any]:
    tid = "std-elevation-pressure-baro-calc"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    elev, alt, oat = d.get("field_elev_ft"), d.get("altimeter_inhg"), d.get("oat_c")
    if elev is None or alt is None or oat is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_BARO_FIELDS"}
    if not all(_is_num(v) for v in (elev, alt, oat)):
        return {"task_id": tid, "status": "invalid", "error": "NON_NUMERIC_BARO"}
    ef, af, of = float(elev), float(alt), float(oat)
    if not (-1500.0 <= ef <= 30000.0) or not (25.0 <= af <= 33.0) or not (-70.0 <= of <= 65.0):
        return {"task_id": tid, "status": "invalid", "error": "BARO_OUT_OF_RANGE"}
    pa_ft = ef + 145366.45 * (1.0 - (af / 29.92126) ** 0.190284)
    isa_c = 15.0 - 0.0019812 * pa_ft
    isa_dev = of - isa_c
    # Station pressure ratio from pressure altitude
    p_ratio = (1.0 - pa_ft / 145366.45) ** 5.2558797
    t_ratio = (of + 273.15) / 288.15
    da_ft = 145366.45 * (1.0 - (p_ratio / t_ratio) ** 0.234969)
    return {
        "task_id": tid, "status": "valid",
        "pressure_alt_ft": _r(pa_ft, 2), "pressure_alt_m": _r(pa_ft * 0.3048, 2),
        "isa_temp_c": _r(isa_c, 2), "isa_dev_c": _r(isa_dev, 2),
        "density_alt_ft": _r(da_ft, 2), "density_alt_m": _r(da_ft * 0.3048, 2),
    }


def _t_hi_wc(raw: str) -> dict[str, Any]:
    tid = "std-heat-index-wind-chill-calc"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    tf, rh, wm = d.get("temp_f"), d.get("rh_pct"), d.get("wind_mph")
    if tf is None or (rh is None and wm is None):
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_WEATHER_FIELDS"}
    if not _is_num(tf):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_TEMP_F"}
    if rh is not None and (not _is_num(rh) or not (0.0 <= float(rh) <= 100.0)):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_RH_PCT"}
    if wm is not None and (not _is_num(wm) or float(wm) < 0.0):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_WIND_MPH"}
    t = float(tf)
    hi_app = False
    hi_val = None
    if rh is not None and t >= 80.0:
        r = float(rh)
        hi_app = True
        simple = 0.5 * (t + 61.0 + (t - 68.0) * 1.2 + r * 0.094)
        if 0.5 * (simple + t) < 80.0:
            hi = simple
        else:
            hi = (-42.379 + 2.04901523 * t + 10.14333127 * r - 0.22475541 * t * r
                  - 6.83783e-3 * t * t - 5.481717e-2 * r * r + 1.22874e-3 * t * t * r
                  + 8.5282e-4 * t * r * r - 1.99e-6 * t * t * r * r)
            if r < 13.0 and 80.0 <= t <= 112.0:
                hi -= ((13.0 - r) / 4.0) * math.sqrt((17.0 - abs(t - 95.0)) / 17.0)
            elif r > 85.0 and 80.0 <= t <= 87.0:
                hi += ((r - 85.0) / 10.0) * ((87.0 - t) / 5.0)
        hi_val = _r(hi, 2)
    wc_app = False
    wc_val = None
    if wm is not None and t <= 50.0 and float(wm) >= 3.0:
        v = float(wm)
        wc_app = True
        v16 = v ** 0.16
        wc_val = _r(35.74 + 0.6215 * t - 35.75 * v16 + 0.4275 * t * v16, 2)
    return {
        "task_id": tid, "status": "valid",
        "heat_index_applicable": hi_app, "heat_index_f": hi_val,
        "wind_chill_applicable": wc_app, "wind_chill_f": wc_val,
    }


def _t_kepler(raw: str) -> dict[str, Any]:
    tid = "std-orbital-kepler-vis-viva-calc"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    mu, rp, ra, rt = d.get("mu_km3_s2"), d.get("r_peri_km"), d.get("r_apo_km"), d.get("r_target_km")
    if mu is None or rp is None or ra is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_ORBIT_PARAMS"}
    if not all(_is_num(v) for v in (mu, rp, ra)) or (rt is not None and not _is_num(rt)):
        return {"task_id": tid, "status": "invalid", "error": "NON_NUMERIC_ORBIT"}
    muf, rpf, raf = float(mu), float(rp), float(ra)
    if muf <= 0.0 or rpf <= 0.0 or raf < rpf or (rt is not None and float(rt) <= 0.0):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_ORBIT_GEOMETRY"}
    a = 0.5 * (rpf + raf)
    ecc = (raf - rpf) / (raf + rpf)
    period = 2.0 * math.pi * math.sqrt((a ** 3) / muf)
    vp = math.sqrt(muf * (2.0 / rpf - 1.0 / a))
    va = math.sqrt(muf * (2.0 / raf - 1.0 / a))
    h_ang = rpf * vp
    hohmann = None
    if rt is not None:
        if abs(raf - rpf) > 1e-9:
            return {"task_id": tid, "status": "invalid", "error": "HOHMANN_REQUIRES_CIRCULAR"}
        r2 = float(rt)
        r1 = rpf
        at = 0.5 * (r1 + r2)
        v1_circ = math.sqrt(muf / r1)
        v2_circ = math.sqrt(muf / r2)
        vt1 = math.sqrt(muf * (2.0 / r1 - 1.0 / at))
        vt2 = math.sqrt(muf * (2.0 / r2 - 1.0 / at))
        dv1 = abs(vt1 - v1_circ)
        dv2 = abs(v2_circ - vt2)
        hohmann = {"dv1_km_s": _r(dv1), "dv2_km_s": _r(dv2), "dv_total_km_s": _r(dv1 + dv2), "transfer_time_s": _r(math.pi * math.sqrt((at ** 3) / muf), 2)}
    return {
        "task_id": tid, "status": "valid", "semi_major_km": _r(a, 4), "eccentricity": _r(ecc),
        "period_s": _r(period, 2), "v_peri_km_s": _r(vp), "v_apo_km_s": _r(va),
        "specific_ang_mom_km2_s": _r(h_ang, 4), "hohmann": hohmann,
    }


def _t_rocket(raw: str) -> dict[str, Any]:
    tid = "std-rocket-tsiolkovsky-isp-calc"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    stages = d.get("stages")
    payload = d.get("payload_kg", 0.0)
    if stages is None or (isinstance(stages, list) and not stages):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_STAGES"}
    if not isinstance(stages, list) or not _is_num(payload) or float(payload) < 0.0:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_STAGE_SPEC"}
    parsed = []
    for st in stages:
        if not isinstance(st, dict):
            return {"task_id": tid, "status": "invalid", "error": "STAGE_NOT_OBJECT"}
        dry, prop, isp, thr = st.get("dry_kg"), st.get("prop_kg"), st.get("isp_s"), st.get("thrust_n")
        if not all(_is_num(v) and float(v) > 0.0 for v in (dry, prop, isp, thr)):
            return {"task_id": tid, "status": "invalid", "error": "NON_POSITIVE_STAGE_PARAM"}
        parsed.append((float(dry), float(prop), float(isp), float(thr)))
    # Stack from top stage (last) down to booster (index 0)
    upper_mass = float(payload)
    stage_out = []
    total_dv = 0.0
    for idx in range(len(parsed) - 1, -1, -1):
        dry, prop, isp, thr = parsed[idx]
        m0 = upper_mass + dry + prop
        mf = upper_mass + dry
        ve = isp * G0
        dv = ve * math.log(m0 / mf)
        total_dv += dv
        pmf = prop / (dry + prop)
        mdot = thr / ve
        burn_s = prop / mdot
        twr = thr / (m0 * G0)
        stage_out.append({"stage": idx + 1, "m0_kg": _r(m0, 2), "mf_kg": _r(mf, 2), "dv_m_s": _r(dv, 3), "prop_mass_frac": _r(pmf), "burn_time_s": _r(burn_s, 3), "liftoff_twr": _r(twr, 4)})
        upper_mass = m0
    stage_out.reverse()
    return {"task_id": tid, "status": "valid", "total_dv_m_s": _r(total_dv, 3), "stages": stage_out}


def _t_decay(raw: str) -> dict[str, Any]:
    tid = "std-radioactive-decay-activity-calc"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    hl, a0, dt = d.get("half_life_s"), d.get("initial_activity_bq"), d.get("elapsed_s")
    mm, d1, d2 = d.get("molar_mass_g_mol"), d.get("dist1_m"), d.get("dist2_m")
    if hl is None or a0 is None or dt is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_DECAY_PARAMS"}
    if not all(_is_num(v) for v in (hl, a0, dt)) or float(hl) <= 0.0 or float(a0) < 0.0 or float(dt) < 0.0:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_DECAY_PARAMS"}
    if mm is not None and (not _is_num(mm) or float(mm) <= 0.0):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_MOLAR_MASS"}
    if (d1 is not None or d2 is not None) and (d1 is None or d2 is None or not (_is_num(d1) and _is_num(d2)) or float(d1) <= 0.0 or float(d2) <= 0.0):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_DISTANCES"}
    lam = math.log(2.0) / float(hl)
    rem = float(a0) * math.exp(-lam * float(dt))
    sa = (lam * N_AVOGADRO / float(mm)) if mm is not None else None
    inv_sq = ((float(d1) / float(d2)) ** 2) if (d1 is not None and d2 is not None) else None
    return {
        "task_id": tid, "status": "valid",
        "lambda_s_inv": float(f"{lam:.6e}"), "remaining_activity_bq": _r(rem, 4),
        "specific_activity_bq_g": None if sa is None else float(f"{sa:.6e}"),
        "exposure_rate_ratio": _r(inv_sq),
    }


def _t_ph(raw: str) -> dict[str, Any]:
    tid = "std-ph-henderson-hasselbalch-calc"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    pka, ca, cb = d.get("pka"), d.get("acid_m"), d.get("base_m")
    if pka is None or ca is None or cb is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_PH_PARAMS"}
    if not all(_is_num(v) for v in (pka, ca, cb)):
        return {"task_id": tid, "status": "invalid", "error": "NON_NUMERIC_PH_PARAM"}
    pkaf, caf, cbf = float(pka), float(ca), float(cb)
    if not (0.0 < pkaf < 14.0) or caf <= 0.0 or cbf < 0.0:
        return {"task_id": tid, "status": "invalid", "error": "OUT_OF_RANGE_PH_PARAM"}
    ka = 10.0 ** (-pkaf)
    ph_hh = (pkaf + math.log10(cbf / caf)) if cbf > 0.0 else None
    # Exact quadratic [H+]^2 + (cb + Ka)[H+] - Ka*ca = 0
    b_coef = cbf + ka
    h_plus = 0.5 * (-b_coef + math.sqrt(b_coef * b_coef + 4.0 * ka * caf))
    ph_exact = -math.log10(h_plus)
    c_tot = caf + cbf
    beta = math.log(10.0) * (c_tot * ka * h_plus / ((ka + h_plus) ** 2) + h_plus + 1e-14 / h_plus)
    return {
        "task_id": tid, "status": "valid", "ph_hh": _r(ph_hh, 4),
        "ph_exact": _r(ph_exact, 4), "h_plus_m": float(f"{h_plus:.6e}"),
        "buffer_capacity_beta": _r(beta),
    }


def _t_reliability(raw: str) -> dict[str, Any]:
    tid = "std-reliability-mtbf-weibull-calc"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    ttt, fails, mis = d.get("total_time_h"), d.get("failures"), d.get("mission_h")
    sk, sn = d.get("system_k", 1), d.get("system_n", 1)
    wb, we = d.get("weibull_beta"), d.get("weibull_eta")
    if ttt is None or fails is None or mis is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_RELIABILITY_PARAMS"}
    if not (_is_num(ttt) and _is_int(fails) and _is_num(mis) and _is_int(sk) and _is_int(sn)):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_RELIABILITY_TYPES"}
    tttf, misf = float(ttt), float(mis)
    if tttf <= 0.0 or fails < 1 or misf < 0.0 or sk < 1 or sn < sk or sn > 100:
        return {"task_id": tid, "status": "invalid", "error": "OUT_OF_RANGE_RELIABILITY"}
    if (wb is not None or we is not None) and (wb is None or we is None or not (_is_num(wb) and _is_num(we)) or float(wb) <= 0.0 or float(we) <= 0.0):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_WEIBULL_PARAMS"}
    mtbf = tttf / fails
    rc = math.exp(-misf / mtbf)
    rsys = sum(math.comb(sn, i) * (rc ** i) * ((1.0 - rc) ** (sn - i)) for i in range(sk, sn + 1))
    b10 = rw = None
    if wb is not None and we is not None:
        wbf, wef = float(wb), float(we)
        b10 = wef * ((-math.log(0.9)) ** (1.0 / wbf))
        rw = math.exp(-((misf / wef) ** wbf))
    return {
        "task_id": tid, "status": "valid", "mtbf_h": _r(mtbf, 4),
        "component_reliability": _r(rc), "system_k_of_n_reliability": _r(rsys),
        "weibull_b10_h": _r(b10, 4), "weibull_reliability": _r(rw),
    }


_SI_PREFIX = {
    "T": Decimal("1e12"), "G": Decimal("1e9"), "M": Decimal("1e6"), "k": Decimal("1e3"),
    "m": Decimal("1e-3"), "u": Decimal("1e-6"), "\u00b5": Decimal("1e-6"), "\u03bc": Decimal("1e-6"),
    "n": Decimal("1e-9"), "p": Decimal("1e-12"),
}
_IEC_PREFIX = {
    "Ki": Decimal(1024), "Mi": Decimal(1024 ** 2), "Gi": Decimal(1024 ** 3),
    "Ti": Decimal(1024 ** 4), "Pi": Decimal(1024 ** 5),
}
_BASE_UNITS = ("Hz", "B", "b", "V", "A", "W", "F", "H", "J", "N", "Pa", "s", "m", "g", "L", "ohm", "\u03a9")


def _t_si_units(raw: str) -> dict[str, Any]:
    tid = "std-si-prefix-unit-parse"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    arr = d.get("si_units")
    if arr is None or (isinstance(arr, list) and not arr):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SI_UNITS"}
    if not isinstance(arr, list) or not all(isinstance(x, str) for x in arr):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SI_LIST"}
    out = []
    for item in arr:
        s = item.strip()
        m = re.fullmatch(r"([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*([A-Za-z\u00b5\u03bc\u03a9]+)", s)
        if not m:
            return {"task_id": tid, "status": "invalid", "error": "UNPARSEABLE_UNIT_LITERAL"}
        try:
            num = Decimal(m.group(1))
        except InvalidOperation:
            return {"task_id": tid, "status": "invalid", "error": "INVALID_NUMBER"}
        if not num.is_finite():
            return {"task_id": tid, "status": "invalid", "error": "NON_FINITE_NUMBER"}
        usym = m.group(2)
        scale = Decimal(1)
        pref = ""
        base = None
        if usym in _BASE_UNITS:
            base = usym
        else:
            for pfx, fac in _IEC_PREFIX.items():
                if usym.startswith(pfx) and usym[len(pfx):] in ("B", "b"):
                    pref, scale, base = pfx, fac, usym[len(pfx):]
                    break
            if base is None:
                for pfx, fac in _SI_PREFIX.items():
                    if usym.startswith(pfx) and usym[len(pfx):] in _BASE_UNITS:
                        pref, scale, base = ("u" if pfx in ("\u00b5", "\u03bc") else pfx), fac, usym[len(pfx):]
                        break
        if base is None:
            return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_UNIT_SYMBOL"}
        canon_base = "ohm" if base == "\u03a9" else base
        scaled = num * scale
        out.append({"input": s, "prefix": pref, "base_unit": canon_base, "base_value": _dec_str(scaled), "base_float": float(scaled)})
    return {"task_id": tid, "status": "valid", "count": len(out), "items": out}


def _t_num_norm(raw: str) -> dict[str, Any]:
    tid = "std-scientific-eng-num-normalize"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    arr = d.get("num_strings")
    if arr is None or (isinstance(arr, list) and not arr):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_NUM_STRINGS"}
    if not isinstance(arr, list) or not all(isinstance(x, str) for x in arr):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_NUM_LIST"}
    out = []
    for item in arr:
        s = item.strip().replace("\u2212", "-").replace("\u2013", "-").replace("_", "").replace(" ", "")
        if not s:
            return {"task_id": tid, "status": "invalid", "error": "EMPTY_NUM_TOKEN"}
        scale = Decimal(1)
        if s[-1] in _SI_PREFIX and (len(s) < 2 or s[-2].isdigit()):
            scale = _SI_PREFIX[s[-1]]
            s = s[:-1]
        # Disambiguate comma/dot separators
        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                # European 1.234,56 -> 1234.56
                if not re.fullmatch(r"[+-]?\d{1,3}(\.\d{3})+,\d+(?:[eE][+-]?\d+)?", s):
                    return {"task_id": tid, "status": "invalid", "error": "AMBIGUOUS_SEPARATORS"}
                s = s.replace(".", "").replace(",", ".")
            else:
                # US 1,234.56 -> 1234.56
                if not re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+\.\d+(?:[eE][+-]?\d+)?", s):
                    return {"task_id": tid, "status": "invalid", "error": "AMBIGUOUS_SEPARATORS"}
                s = s.replace(",", "")
        elif "," in s:
            if re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+", s):
                s = s.replace(",", "")
            elif s.count(",") == 1 and re.fullmatch(r"[+-]?\d+,\d+(?:[eE][+-]?\d+)?", s):
                s = s.replace(",", ".")
            else:
                return {"task_id": tid, "status": "invalid", "error": "AMBIGUOUS_COMMA"}
        try:
            val = Decimal(s)
        except InvalidOperation:
            return {"task_id": tid, "status": "invalid", "error": "UNPARSEABLE_NUMERIC"}
        if not val.is_finite():
            return {"task_id": tid, "status": "invalid", "error": "NON_FINITE_NUMERIC"}
        out.append({"input": item, "canonical": _dec_str(val * scale)})
    return {"task_id": tid, "status": "valid", "count": len(out), "values": out}


def _t_excel_date(raw: str) -> dict[str, Any]:
    tid = "std-excel-serial-date-convert"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    epoch = d.get("excel_epoch")
    ser, iso = d.get("serial"), d.get("iso")
    if epoch is None or (ser is None and iso is None):
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_EXCEL_DATE_FIELDS"}
    if ser is not None and iso is not None:
        return {"task_id": tid, "status": "invalid", "error": "AMBIGUOUS_DIRECTION"}
    if not _is_int(epoch) or epoch not in (1900, 1904):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_EXCEL_EPOCH"}
    if ser is not None:
        if not _is_num(ser):
            return {"task_id": tid, "status": "invalid", "error": "NON_NUMERIC_SERIAL"}
        sf = float(ser)
        min_s = 1.0 if epoch == 1900 else 0.0
        if sf < min_s or sf > 2958465.99999:
            return {"task_id": tid, "status": "invalid", "error": "SERIAL_OUT_OF_RANGE"}
        day_i = int(math.floor(sf))
        frac = sf - day_i
        secs = int(round(frac * 86400.0))
        if secs >= 86400:
            day_i += 1
            secs = 0
        hh, rem = divmod(secs, 3600)
        mm, ss = divmod(rem, 60)
        fictional = (epoch == 1900 and day_i == 60)
        if fictional:
            dstr = "1900-02-29"
        elif epoch == 1900:
            base = date(1899, 12, 31) if day_i < 60 else date(1899, 12, 30)
            dstr = (base + timedelta(days=day_i)).isoformat()
        else:
            dstr = (date(1904, 1, 1) + timedelta(days=day_i)).isoformat()
        iso_out = dstr if secs == 0 else f"{dstr}T{hh:02d}:{mm:02d}:{ss:02d}"
        return {"task_id": tid, "status": "valid", "direction": "serial_to_iso", "epoch": epoch, "iso": iso_out, "fictional_1900_leap_day": fictional}
    if not isinstance(iso, str):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_ISO_STRING"}
    s = iso.strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}):(\d{2}))?", s)
    if not m:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_ISO_FORMAT"}
    y, mo, dy = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hh = int(m.group(4)) if m.group(4) is not None else 0
    mm = int(m.group(5)) if m.group(5) is not None else 0
    ss = int(m.group(6)) if m.group(6) is not None else 0
    if not (0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_TIME_COMPONENT"}
    frac = (hh * 3600 + mm * 60 + ss) / 86400.0
    if y == 1900 and mo == 2 and dy == 29:
        if epoch != 1900:
            return {"task_id": tid, "status": "invalid", "error": "INVALID_CALENDAR_DATE"}
        return {"task_id": tid, "status": "valid", "direction": "iso_to_serial", "epoch": 1900, "serial": _r(60.0 + frac, 6), "fictional_1900_leap_day": True}
    try:
        dt = date(y, mo, dy)
    except ValueError:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_CALENDAR_DATE"}
    if epoch == 1900:
        if dt < date(1900, 1, 1):
            return {"task_id": tid, "status": "invalid", "error": "DATE_BEFORE_EPOCH"}
        day_i = (dt - date(1899, 12, 31)).days if dt < date(1900, 3, 1) else (dt - date(1899, 12, 30)).days
    else:
        if dt < date(1904, 1, 1):
            return {"task_id": tid, "status": "invalid", "error": "DATE_BEFORE_EPOCH"}
        day_i = (dt - date(1904, 1, 1)).days
    return {"task_id": tid, "status": "valid", "direction": "iso_to_serial", "epoch": epoch, "serial": _r(day_i + frac, 6), "fictional_1900_leap_day": False}


def _t_pct(raw: str) -> dict[str, Any]:
    tid = "std-percentage-ratio-normalize"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    arr = d.get("rates")
    if arr is None or (isinstance(arr, list) and not arr):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_RATE_LIST"}
    if not isinstance(arr, list) or not all(isinstance(x, str) for x in arr):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_RATE_LIST"}
    items = []
    for raw_tok in arr:
        tok = raw_tok.strip()
        m_pct = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*%", tok)
        m_bps = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*(?:bps|bp)", tok, re.I)
        m_dec = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)", tok)
        try:
            if m_pct:
                pct = Decimal(m_pct.group(1))
                ratio = pct / Decimal(100)
                bps = pct * Decimal(100)
            elif m_bps:
                bps = Decimal(m_bps.group(1))
                pct = bps / Decimal(100)
                ratio = bps / Decimal(10000)
            elif m_dec:
                ratio = Decimal(m_dec.group(1))
                pct = ratio * Decimal(100)
                bps = ratio * Decimal(10000)
            else:
                return {"task_id": tid, "status": "invalid", "error": "UNPARSEABLE_RATE"}
        except InvalidOperation:
            return {"task_id": tid, "status": "invalid", "error": "UNPARSEABLE_RATE"}
        items.append({"input": tok, "ratio": _dec_str(ratio), "percent": _dec_str(pct), "bps": _dec_str(bps)})
    return {"task_id": tid, "status": "valid", "count": len(items), "rates": items}


DISPATCH = {
    "std-hamming-secded-ecc-check": _t_hamming,
    "std-fixed-point-qformat-convert": _t_qformat,
    "std-signal-fft-bin-nyquist-calc": _t_fft,
    "std-pcb-microstrip-impedance-calc": _t_pcb,
    "std-conduction-convection-rvalue": _t_rvalue,
    "std-elevation-pressure-baro-calc": _t_baro,
    "std-heat-index-wind-chill-calc": _t_hi_wc,
    "std-orbital-kepler-vis-viva-calc": _t_kepler,
    "std-rocket-tsiolkovsky-isp-calc": _t_rocket,
    "std-radioactive-decay-activity-calc": _t_decay,
    "std-ph-henderson-hasselbalch-calc": _t_ph,
    "std-reliability-mtbf-weibull-calc": _t_reliability,
    "std-si-prefix-unit-parse": _t_si_units,
    "std-scientific-eng-num-normalize": _t_num_norm,
    "std-excel-serial-date-convert": _t_excel_date,
    "std-percentage-ratio-normalize": _t_pct,
}


def _parse_envelope(text: str) -> tuple[str | None, str | None, str | None]:
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = norm.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if len(lines) < 3:
        return None, None, "FIX: output TASK: <task_id>, BEGIN_DOC, exact input, END_DOC."
    if not lines[0].startswith("TASK:"):
        return None, None, "FIX: line 1 must start with 'TASK: <exact task_id>' (never raw JSON or fences)."
    tid = lines[0][5:].strip()
    if tid not in TASK_SET:
        return None, None, f"FIX: unknown TASK id {tid!r}. Use an exact task_id from SKILL.md."
    if lines[1].strip() != "BEGIN_DOC":
        return None, None, "FIX: line 2 must be 'BEGIN_DOC'."
    end_positions = [i for i in range(2, len(lines)) if lines[i].strip() == "END_DOC"]
    if not end_positions:
        return None, None, "FIX: missing closing 'END_DOC' line."
    if len(end_positions) > 1 or end_positions[0] != len(lines) - 1:
        return None, None, "FIX: stop immediately after the first and only 'END_DOC' line."
    return tid, "\n".join(lines[2 : end_positions[0]]), None


def render(text: str) -> str:
    tid, body, err = _parse_envelope(text)
    if err is not None or tid is None or body is None:
        raise ValueError(err or "FIX: invalid envelope")
    det = _detect(body)
    if det is not None and det != tid:
        raise ValueError(f"FIX: input matches task {det!r}, not {tid!r}. Update line 1 to 'TASK: {det}'.")
    return json.dumps(DISPATCH[tid](body), sort_keys=True, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render Suite 18 engineering/physics/ID report")
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    try:
        print(render(open(args.input, encoding="utf-8").read()))
        return 0
    except ValueError as exc:
        print(str(exc))
        return 1
    except Exception as exc:
        print(f"FIX: render error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
