#!/usr/bin/env python3
"""Compute eight bounded JSON reports."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
import json
import math
import re
import sys
from typing import Any

TASKS = (
    "std-hamming-secded-ecc-check",
    "std-fixed-point-qformat-convert",
    "std-signal-fft-bin-nyquist-calc",
    "std-conduction-convection-rvalue",
    "std-si-prefix-unit-parse",
    "std-scientific-eng-num-normalize",
    "std-excel-serial-date-convert",
    "std-percentage-ratio-normalize",
)
TASK_SET = frozenset(TASKS)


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
    if isinstance(v, Decimal):
        return _bounded(v)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    return v == 0 or 1e-100 <= abs(v) <= 1e100


def _bounded(v: Decimal) -> bool:
    if not v.is_finite():
        return False
    parts = v.as_tuple()
    return len(parts.digits) <= 128 and abs(parts.exponent) <= 400


def _exact(fn):
    def compute(raw):
        with localcontext() as ctx:
            # Cover the full input exponent range plus all 64 fractional bits.
            ctx.prec = 640
            return fn(raw)
    return compute


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _r(val: float | None, ndigits: int = 6) -> float | None:
    if val is None:
        return None
    out = round(float(val), ndigits)
    return 0.0 if out == 0.0 else out


def _dec_str(d: Decimal) -> str:
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _detect(raw: str) -> str | None:
    try:
        doc = _sloads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(doc, dict):
        return None
    cues = (
        {"hamming_mode"}, {"q_m", "q_n"}, {"sample_rate_hz", "fft_size"},
        {"geometry"}, {"si_units"}, {"num_strings"}, {"excel_epoch"}, {"rates"},
    )
    matches = [task for task, keys in zip(TASKS, cues) if keys.intersection(doc)]
    return matches[0] if len(matches) == 1 else None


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
    if (mode == "encode" and "codeword" in d) or (mode == "decode" and "data_bits" in d):
        return {"task_id": tid, "status": "invalid", "error": "AMBIGUOUS_HAMMING_INPUT"}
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


@_exact
def _t_qformat(raw: str) -> dict[str, Any]:
    tid = "std-fixed-point-qformat-convert"
    try:
        d = json.loads(raw, parse_constant=_deny, object_pairs_hook=_nd, parse_float=Decimal)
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
        if isinstance(val, bool) or not isinstance(val, (int, Decimal)) or not _bounded(Decimal(val)):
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
    if _r(df) == 0 or _r(fsf, 4) == 0:
        return {"task_id": tid, "status": "invalid", "error": "UNRESOLVED_FREQUENCY"}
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
            "nearest_bin": min(nfft // 2, int(round(eb))),
        })
    return {
        "task_id": tid, "status": "valid", "sample_rate_hz": _r(fsf, 4),
        "fft_size": nfft, "bin_resolution_hz": _r(df), "nyquist_hz": _r(nyq, 4),
        "window": win, "coherent_gain": _r(cg), "enbw_bins": _r(enbw),
        "enbw_hz": _r(enbw * df), "tones": tone_rows,
    }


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
            rs.append(math.log1p(thick / rad) / (2.0 * math.pi * k))
            rad = rad_next
        if h_out is not None:
            rs.append(1.0 / (2.0 * math.pi * rad * float(h_out)))
    r_tot = sum(rs)
    if not math.isfinite(r_tot) or _r(r_tot) <= 0:
        return {"task_id": tid, "status": "invalid", "error": "RESISTANCE_OUT_OF_RANGE"}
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


@_exact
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
        if not _bounded(num):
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
        if not math.isfinite(float(scaled)) or (scaled and float(scaled) == 0):
            return {"task_id": tid, "status": "invalid", "error": "FLOAT_OUT_OF_RANGE"}
        out.append({"input": s, "prefix": pref, "base_unit": canon_base, "base_value": _dec_str(scaled), "base_float": float(scaled)})
    return {"task_id": tid, "status": "valid", "count": len(out), "items": out}


@_exact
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
        s = item.strip().replace("\u2212", "-").replace("\u2013", "-")
        if " " in s or "_" in s:
            if not re.fullmatch(r"[+-]?[0-9]{1,3}([ _])[0-9]{3}(?:\1[0-9]{3})*(?:[.,][0-9]+)?(?:[eE][+-]?[0-9]+)?[a-zA-Zµμ]?", s):
                return {"task_id": tid, "status": "invalid", "error": "INVALID_GROUPING"}
            s = s.replace("_", "").replace(" ", "")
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
        if not _bounded(val):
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
        last = 2958465 if epoch == 1900 else 2957003
        if sf < min_s or sf >= last + 1:
            return {"task_id": tid, "status": "invalid", "error": "SERIAL_OUT_OF_RANGE"}
        day_i = int(math.floor(sf))
        frac = sf - day_i
        secs = int(round(frac * 86400.0))
        if secs >= 86400:
            day_i += 1
            secs = 0
        if day_i > last:
            return {"task_id": tid, "status": "invalid", "error": "SERIAL_OUT_OF_RANGE"}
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


@_exact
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
        if sum(c.isdecimal() for c in tok) > 128:
            return {"task_id": tid, "status": "invalid", "error": "RATE_OUT_OF_RANGE"}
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
    "std-conduction-convection-rvalue": _t_rvalue,
    "std-si-prefix-unit-parse": _t_si_units,
    "std-scientific-eng-num-normalize": _t_num_norm,
    "std-excel-serial-date-convert": _t_excel_date,
    "std-percentage-ratio-normalize": _t_pct,
}


def _parse_json_request(text: str) -> tuple[str | None, str | None, str | None]:
    """Keep the payload's original numeric lexemes. Never round-trip through float."""
    invalid = (None, None, "FIX: return only task_id and the complete input object.")
    try:
        obj = _sloads(text)
        if not isinstance(obj, dict) or set(obj) != {"task_id", "input"}:
            return invalid
        task = obj["task_id"]
        if not isinstance(task, str) or task not in TASK_SET or not isinstance(obj["input"], dict):
            return invalid
        decoder = json.JSONDecoder(parse_float=Decimal, parse_constant=_deny, object_pairs_hook=_nd)
        pos = text.index("{") + 1
        for _ in range(2):
            key, end = decoder.raw_decode(text, text.index('"', pos))
            start = text.index(":", end) + 1
            while text[start].isspace():
                start += 1
            _, pos = decoder.raw_decode(text, start)
            if key == "input":
                return task, text[start:pos], None
    except (ValueError, ArithmeticError, RecursionError):
        return invalid
    return invalid


def _parse_envelope(text: str) -> tuple[str | None, str | None, str | None]:
    if text.lstrip().startswith("{"):
        return _parse_json_request(text)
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
    if any(ln.strip() == "BEGIN_DOC" or ln.startswith("TASK:") for ln in lines[2:-1]):
        return None, None, "FIX: return a single envelope."
    return tid, "\n".join(lines[2 : end_positions[0]]), None


def render(text: str) -> str:
    tid, body, err = _parse_envelope(text)
    if err is not None or tid is None or body is None:
        raise ValueError(err or "FIX: invalid envelope")
    det = _detect(body)
    if det is None:
        raise ValueError("FIX: copy one JSON object with exactly one recognizable task.")
    if det != tid:
        raise ValueError(f"FIX: input matches task {det!r}, not {tid!r}. Set task_id to {det!r}.")
    return json.dumps(DISPATCH[tid](body), sort_keys=True, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render numeric JSON report")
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
