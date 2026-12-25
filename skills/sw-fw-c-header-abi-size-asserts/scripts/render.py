#!/usr/bin/env python3
"""Deterministic renderer for sw-fw-c-header-abi-size-asserts."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "sw-fw-c-header-abi-size-asserts": "sw-fw-c-header-abi-size-asserts",
  "sw-fw-canfd-bit-timing-solve": "sw-fw-canfd-bit-timing-solve",
  "sw-fw-canopen-cobid-audit": "sw-fw-canopen-cobid-audit",
  "sw-fw-clock-tree-pll-bounds": "sw-fw-clock-tree-pll-bounds",
  "sw-fw-cmsis-svd-bitfield-audit": "sw-fw-cmsis-svd-bitfield-audit",
  "sw-fw-dac-wavetable-harmonic": "sw-fw-dac-wavetable-harmonic",
  "sw-fw-decoupling-cap-pin-audit": "sw-fw-decoupling-cap-pin-audit",
  "sw-fw-devicetree-dts-conflict": "sw-fw-devicetree-dts-conflict",
  "sw-fw-dma-cacheline-align-check": "sw-fw-dma-cacheline-align-check",
  "sw-fw-dma-prio-arbiter-audit": "sw-fw-dma-prio-arbiter-audit",
  "sw-fw-eeprom-endian-crc-layout": "sw-fw-eeprom-endian-crc-layout",
  "sw-fw-elf-ram-bloat-audit": "sw-fw-elf-ram-bloat-audit",
  "sw-fw-emc-clock-harmonics-table": "sw-fw-emc-clock-harmonics-table",
  "sw-fw-encoder-rpm-timer-calc": "sw-fw-encoder-rpm-timer-calc",
  "sw-fw-hwrev-adc-strap-ladder": "sw-fw-hwrev-adc-strap-ladder",
  "sw-fw-i2c-rise-time-pullup-calc": "sw-fw-i2c-rise-time-pullup-calc",
  "sw-fw-ihex-srec-verify-convert": "sw-fw-ihex-srec-verify-convert",
  "sw-fw-kicad-netlist-erc-audit": "sw-fw-kicad-netlist-erc-audit",
  "sw-fw-ld-linker-overlap-audit": "sw-fw-ld-linker-overlap-audit",
  "sw-fw-ldo-dropout-ripple-audit": "sw-fw-ldo-dropout-ripple-audit"
}
REQ_FIELDS = {
  "sw-fw-c-header-abi-size-asserts": [
    "payload_b",
    "align_b",
    "wire_b"
  ],
  "sw-fw-canfd-bit-timing-solve": [
    "clk_khz",
    "bitrate",
    "prescaler"
  ],
  "sw-fw-canopen-cobid-audit": [
    "pdos",
    "collisions",
    "over_8b"
  ],
  "sw-fw-clock-tree-pll-bounds": [
    "hse_mhz",
    "pll_m",
    "pll_n",
    "pll_p"
  ],
  "sw-fw-cmsis-svd-bitfield-audit": [
    "svd_spec"
  ],
  "sw-fw-dac-wavetable-harmonic": [
    "dac_bits",
    "lut_len",
    "timer_hz"
  ],
  "sw-fw-decoupling-cap-pin-audit": [
    "vdd_pins",
    "caps_100n",
    "bulk_uf"
  ],
  "sw-fw-devicetree-dts-conflict": [
    "nodes",
    "reg_ovlp",
    "irq_dup",
    "bad_ph"
  ],
  "sw-fw-dma-cacheline-align-check": [
    "buf_addr",
    "buf_len",
    "line_b"
  ],
  "sw-fw-dma-prio-arbiter-audit": [
    "ahb_mbps",
    "hi_mbps",
    "lo_mbps"
  ],
  "sw-fw-eeprom-endian-crc-layout": [
    "payload_b",
    "page_b",
    "crc_b"
  ],
  "sw-fw-elf-ram-bloat-audit": [
    "nm_dump",
    "sram_kb",
    "bloat_min_b"
  ],
  "sw-fw-emc-clock-harmonics-table": [
    "clk_mhz",
    "band_lo",
    "band_hi"
  ],
  "sw-fw-encoder-rpm-timer-calc": [
    "ppr",
    "max_rpm",
    "tmr_hz"
  ],
  "sw-fw-hwrev-adc-strap-ladder": [
    "revs",
    "adc_bits",
    "guard_cnt"
  ],
  "sw-fw-i2c-rise-time-pullup-calc": [
    "vdd_mv",
    "cbus_pf",
    "tr_ns"
  ],
  "sw-fw-ihex-srec-verify-convert": [
    "records",
    "bad_csum",
    "gaps"
  ],
  "sw-fw-kicad-netlist-erc-audit": [
    "netlist_spec"
  ],
  "sw-fw-ld-linker-overlap-audit": [
    "start_a",
    "len_a",
    "start_b",
    "len_b"
  ],
  "sw-fw-ldo-dropout-ripple-audit": [
    "vin_mv",
    "vout_mv",
    "imax_ma",
    "drop_mv"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-fw-c-header-abi-size-asserts": [
    "align_b",
    "payload_b",
    "wire_b"
  ],
  "sw-fw-canfd-bit-timing-solve": [
    "bitrate",
    "clk_khz",
    "prescaler"
  ],
  "sw-fw-canopen-cobid-audit": [
    "collisions",
    "over_8b",
    "pdos"
  ],
  "sw-fw-clock-tree-pll-bounds": [
    "hse_mhz",
    "pll_m",
    "pll_n",
    "pll_p"
  ],
  "sw-fw-cmsis-svd-bitfield-audit": [
    "svd_spec"
  ],
  "sw-fw-dac-wavetable-harmonic": [
    "dac_bits",
    "lut_len",
    "timer_hz"
  ],
  "sw-fw-decoupling-cap-pin-audit": [
    "bulk_uf",
    "caps_100n",
    "vdd_pins"
  ],
  "sw-fw-devicetree-dts-conflict": [
    "bad_ph",
    "irq_dup",
    "nodes",
    "reg_ovlp"
  ],
  "sw-fw-dma-cacheline-align-check": [
    "buf_addr",
    "buf_len",
    "line_b"
  ],
  "sw-fw-dma-prio-arbiter-audit": [
    "ahb_mbps",
    "hi_mbps",
    "lo_mbps"
  ],
  "sw-fw-eeprom-endian-crc-layout": [
    "crc_b",
    "page_b",
    "payload_b"
  ],
  "sw-fw-elf-ram-bloat-audit": [
    "bloat_min_b",
    "nm_dump",
    "sram_kb"
  ],
  "sw-fw-emc-clock-harmonics-table": [
    "band_hi",
    "band_lo",
    "clk_mhz"
  ],
  "sw-fw-encoder-rpm-timer-calc": [
    "max_rpm",
    "ppr",
    "tmr_hz"
  ],
  "sw-fw-hwrev-adc-strap-ladder": [
    "adc_bits",
    "guard_cnt",
    "revs"
  ],
  "sw-fw-i2c-rise-time-pullup-calc": [
    "cbus_pf",
    "tr_ns",
    "vdd_mv"
  ],
  "sw-fw-ihex-srec-verify-convert": [
    "bad_csum",
    "gaps",
    "records"
  ],
  "sw-fw-kicad-netlist-erc-audit": [
    "netlist_spec"
  ],
  "sw-fw-ld-linker-overlap-audit": [
    "len_a",
    "len_b",
    "start_a",
    "start_b"
  ],
  "sw-fw-ldo-dropout-ripple-audit": [
    "drop_mv",
    "imax_ma",
    "vin_mv",
    "vout_mv"
  ]
}.items()}
CSV_MODES = {}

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
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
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
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    ROUTES = {
        "abi_size": "sw-fw-c-header-abi-size-asserts",
        "canfd_btr": "sw-fw-canfd-bit-timing-solve",
        "can_cobid": "sw-fw-canopen-cobid-audit",
        "pll_bounds": "sw-fw-clock-tree-pll-bounds",
        "svd_bits": "sw-fw-cmsis-svd-bitfield-audit",
    }

    def fn_render_abi_size(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pb = u.int_in(d["payload_b"], 1, 65536)
        al = u.int_in(d["align_b"], 1, 64)
        wb = u.int_in(d["wire_b"], 1, 65536)
        if None in (pb, al, wb) or (al & (al - 1)) != 0:
            return u.inv(tid, "bad_input")
        padded = ((pb + al - 1) // al) * al
        pad_b = padded - pb
        exact = padded == wb
        return {
            "task_id": tid,
            "status": "valid",
            "padded_bytes": padded,
            "pad_bytes": pad_b,
            "abi_match": exact,
        }

    def fn_render_canfd_btr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ck = u.int_in(d["clk_khz"], 1000, 160000)
        br = u.int_in(d["bitrate"], 10, 8000)
        pr = u.int_in(d["prescaler"], 1, 256)
        if None in (ck, br, pr):
            return u.inv(tid, "bad_input")
        tq = u.div_he(ck, br * pr)
        tseg1 = u.div_he(tq * 8, 10) - 1 if tq >= 4 else 0
        tseg2 = tq - 1 - tseg1 if tq >= 4 else 0
        sp_bps = u.div_he((1 + tseg1) * 10000, tq) if tq > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "tq_total": tq,
            "tseg1": tseg1,
            "tseg2": tseg2,
            "sample_bps": sp_bps,
            "timing_ok": tq >= 8 and 7500 <= sp_bps <= 8750,
        }

    def fn_render_can_cobid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pd = u.int_in(d["pdos"], 1, 256)
        cl = u.int_in(d["collisions"], 0, 256)
        ov = u.int_in(d["over_8b"], 0, 256)
        if None in (pd, cl, ov) or cl > pd or ov > pd:
            return u.inv(tid, "bad_input")
        bad = cl + ov
        clean_bps = u.div_he(max(0, pd - bad) * 10000, pd)
        return {
            "task_id": tid,
            "status": "valid",
            "fault_count": bad,
            "clean_bps": clean_bps,
            "eds_pass": bad == 0,
        }

    def fn_render_pll_bounds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hs = u.int_in(d["hse_mhz"], 4, 64)
        pm = u.int_in(d["pll_m"], 1, 63)
        pn = u.int_in(d["pll_n"], 50, 512)
        pp = u.int_in(d["pll_p"], 2, 16)
        if None in (hs, pm, pn, pp):
            return u.inv(tid, "bad_input")
        vco_in = u.div_he(hs * 1000, pm)
        vco_out = u.div_he(hs * pn, pm)
        sysclk = u.div_he(vco_out, pp)
        in_spec = 1000 <= vco_in <= 2000 and 192 <= vco_out <= 432 and sysclk <= 180
        return {
            "task_id": tid,
            "status": "valid",
            "vco_in_khz": vco_in,
            "vco_mhz": vco_out,
            "sysclk_mhz": sysclk,
            "pll_in_spec": in_spec,
        }

    def fn_render_svd_bits(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["svd_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        segs = [p.strip() for p in s.split(";") if p.strip()]
        if len(segs) < 2:
            return u.inv(tid, "bad_input")
        hcols = [c.strip() for c in segs[0].split("|")]
        if len(hcols) != 2 or not hcols[0].startswith("reg=") or not hcols[1].startswith("width="):
            return u.inv(tid, "bad_input")
        rname = hcols[0][4:].strip()
        rwidth = u.csv_int(hcols[1][6:].strip(), 8, 32)
        if not rname or not all(ch.isalnum() or ch == "_" for ch in rname) or rwidth not in (8, 16, 32):
            return u.inv(tid, "bad_input")
        fields = []
        seen = set()
        oob = []
        macros = []
        for seg in segs[1:]:
            cols = [c.strip() for c in seg.split("|")]
            if len(cols) != 4 or cols[0] != "field":
                return u.inv(tid, "bad_input")
            fn = cols[1]
            lsb = u.csv_int(cols[2], 0, 63)
            wid = u.csv_int(cols[3], 1, 32)
            if not fn or fn in seen or not all(ch.isalnum() or ch == "_" for ch in fn) or lsb is None or wid is None:
                return u.inv(tid, "bad_input")
            seen.add(fn)
            msb = lsb + wid - 1
            fields.append((fn, lsb, msb))
            if lsb + wid > rwidth:
                oob.append(fn)
            mask = ((1 << wid) - 1) << lsb
            macros.append("#define " + rname + "_" + fn + "_MASK 0x" + format(mask, "08X") + "U")
        ovlp = set()
        for i in range(len(fields)):
            f1, l1, m1 = fields[i]
            for j in range(i + 1, len(fields)):
                f2, l2, m2 = fields[j]
                if max(l1, l2) <= min(m1, m2):
                    ovlp.add(f1)
                    ovlp.add(f2)
        ovlp_s = sorted(ovlp)
        oob.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(fields),
            "overlap_fields": ovlp_s,
            "oob_fields": oob,
            "mask_macros": macros,
            "svd_clean": len(ovlp_s) == 0 and len(oob) == 0,
        }

    RENDER_FNS = {
        "sw-fw-c-header-abi-size-asserts": fn_render_abi_size,
        "sw-fw-canfd-bit-timing-solve": fn_render_canfd_btr,
        "sw-fw-canopen-cobid-audit": fn_render_can_cobid,
        "sw-fw-clock-tree-pll-bounds": fn_render_pll_bounds,
        "sw-fw-cmsis-svd-bitfield-audit": fn_render_svd_bits,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "dac_wave": "sw-fw-dac-wavetable-harmonic",
        "decap_pin": "sw-fw-decoupling-cap-pin-audit",
        "dts_ovl": "sw-fw-devicetree-dts-conflict",
        "dma_align": "sw-fw-dma-cacheline-align-check",
        "dma_arb": "sw-fw-dma-prio-arbiter-audit",
    }

    def fn_render_dac_wave(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        db = u.int_in(d["dac_bits"], 8, 16)
        ll = u.int_in(d["lut_len"], 8, 4096)
        th = u.int_in(d["timer_hz"], 1000, 10000000)
        if None in (db, ll, th) or db not in (8, 12, 16):
            return u.inv(tid, "bad_input")
        tone_hz = u.div_he(th, ll)
        sqnr_db = db * 6 + 2
        nyquist_ok = ll >= 16 and tone_hz <= 20000
        return {
            "task_id": tid,
            "status": "valid",
            "tone_hz": tone_hz,
            "sqnr_db": sqnr_db,
            "audio_ok": nyquist_ok,
        }

    def fn_render_decap_pin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        vp = u.int_in(d["vdd_pins"], 1, 500)
        cp = u.int_in(d["caps_100n"], 0, 500)
        bk = u.int_in(d["bulk_uf"], 0, 10000)
        if None in (vp, cp, bk):
            return u.inv(tid, "bad_input")
        short_caps = max(0, vp - cp)
        cov_bps = u.div_he(min(cp, vp) * 10000, vp)
        rail_ok = short_caps == 0 and bk >= 10
        return {
            "task_id": tid,
            "status": "valid",
            "missing_caps": short_caps,
            "cov_bps": cov_bps,
            "rail_pass": rail_ok,
        }

    def fn_render_dts_ovl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        nd = u.int_in(d["nodes"], 1, 5000)
        ro = u.int_in(d["reg_ovlp"], 0, 5000)
        id_ = u.int_in(d["irq_dup"], 0, 5000)
        bp = u.int_in(d["bad_ph"], 0, 5000)
        if None in (nd, ro, id_, bp) or ro > nd or id_ > nd or bp > nd:
            return u.inv(tid, "bad_input")
        tot_err = ro + id_ + bp
        ok_n = max(0, nd - tot_err)
        clean_bps = u.div_he(ok_n * 10000, nd)
        return {
            "task_id": tid,
            "status": "valid",
            "conflict_total": tot_err,
            "clean_bps": clean_bps,
            "dts_clean": tot_err == 0,
        }

    def fn_render_dma_align(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ba = u.int_in(d["buf_addr"], 0, 4294967295)
        bl = u.int_in(d["buf_len"], 1, 1048576)
        lb = u.int_in(d["line_b"], 16, 128)
        if None in (ba, bl, lb) or (lb & (lb - 1)) != 0:
            return u.inv(tid, "bad_input")
        addr_ok = (ba % lb) == 0
        len_ok = (bl % lb) == 0
        lines_n = (bl + lb - 1) // lb
        return {
            "task_id": tid,
            "status": "valid",
            "addr_aligned": addr_ok,
            "len_aligned": len_ok,
            "cache_lines": lines_n,
            "dma_safe": addr_ok and len_ok,
        }

    def fn_render_dma_arb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ab = u.int_in(d["ahb_mbps"], 10, 10000)
        hm = u.int_in(d["hi_mbps"], 0, 10000)
        lm = u.int_in(d["lo_mbps"], 0, 10000)
        if None in (ab, hm, lm):
            return u.inv(tid, "bad_input")
        tot_m = hm + lm
        util_bps = u.div_he(tot_m * 10000, ab)
        hi_bps = u.div_he(hm * 10000, ab)
        starve = util_bps > 8500 or hi_bps > 7000
        return {
            "task_id": tid,
            "status": "valid",
            "total_mbps": tot_m,
            "util_bps": util_bps,
            "hi_prio_bps": hi_bps,
            "starve_risk": starve,
        }

    RENDER_FNS = {
        "sw-fw-dac-wavetable-harmonic": fn_render_dac_wave,
        "sw-fw-decoupling-cap-pin-audit": fn_render_decap_pin,
        "sw-fw-devicetree-dts-conflict": fn_render_dts_ovl,
        "sw-fw-dma-cacheline-align-check": fn_render_dma_align,
        "sw-fw-dma-prio-arbiter-audit": fn_render_dma_arb,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "eep_crc": "sw-fw-eeprom-endian-crc-layout",
        "elf_sram": "sw-fw-elf-ram-bloat-audit",
        "emc_harm": "sw-fw-emc-clock-harmonics-table",
        "enc_rpm": "sw-fw-encoder-rpm-timer-calc",
        "adc_strap": "sw-fw-hwrev-adc-strap-ladder",
    }

    def fn_render_eep_crc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pb = u.int_in(d["payload_b"], 1, 65536)
        pg = u.int_in(d["page_b"], 16, 512)
        cb = u.int_in(d["crc_b"], 2, 4)
        if None in (pb, pg, cb) or cb not in (2, 4):
            return u.inv(tid, "bad_input")
        rec_b = pb + 4 + cb
        pages = (rec_b + pg - 1) // pg
        spare_b = pages * pg - rec_b
        return {
            "task_id": tid,
            "status": "valid",
            "record_bytes": rec_b,
            "pages_used": pages,
            "spare_bytes": spare_b,
            "single_page": pages == 1,
        }

    def fn_render_elf_sram(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["nm_dump"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        sk = u.int_in(d["sram_kb"], 4, 4096)
        bm = u.int_in(d["bloat_min_b"], 64, 65536)
        if sk is None or bm is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in s.split(";") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        hexch = set("0123456789abcdefABCDEF")
        seen = set()
        ram_b = 0
        bloat = []
        for row in rows:
            cols = [c.strip() for c in row.split("|")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            addr_h, sz_h, stype, sname = cols
            if not (1 <= len(addr_h) <= 8) or not all(c in hexch for c in addr_h):
                return u.inv(tid, "bad_input")
            if not (1 <= len(sz_h) <= 8) or not all(c in hexch for c in sz_h):
                return u.inv(tid, "bad_input")
            if stype not in ("B", "b", "D", "d", "R", "r", "T", "t"):
                return u.inv(tid, "bad_input")
            if not (1 <= len(sname) <= 40) or sname in seen or not all(c.isalnum() or c == "_" for c in sname):
                return u.inv(tid, "bad_input")
            seen.add(sname)
            sz = int(sz_h, 16)
            if stype in ("B", "b", "D", "d"):
                ram_b += sz
                if sz >= bm:
                    bloat.append(sname)
        cap_b = sk * 1024
        free_b = cap_b - ram_b
        bloat.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "symbol_count": len(rows),
            "ram_bytes": ram_b,
            "free_bytes": free_b,
            "bloat_symbols": bloat,
            "ram_healthy": ram_b <= cap_b and free_b * 5 >= cap_b and len(bloat) == 0,
        }

    def fn_render_emc_harm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cm = u.int_in(d["clk_mhz"], 1, 500)
        bl = u.int_in(d["band_lo"], 30, 1000)
        bh = u.int_in(d["band_hi"], 30, 1000)
        if None in (cm, bl, bh) or bl >= bh:
            return u.inv(tid, "bad_input")
        hits = sum(1 for k in (1, 3, 5, 7, 9) if bl <= cm * k <= bh)
        h3 = cm * 3
        h5 = cm * 5
        return {
            "task_id": tid,
            "status": "valid",
            "odd_hits": hits,
            "harm3_mhz": h3,
            "harm5_mhz": h5,
            "band_clear": hits == 0,
        }

    def fn_render_enc_rpm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pp = u.int_in(d["ppr"], 10, 20000)
        mr = u.int_in(d["max_rpm"], 10, 60000)
        th = u.int_in(d["tmr_hz"], 10000, 200000000)
        if None in (pp, mr, th):
            return u.inv(tid, "bad_input")
        edge_hz = u.div_he(pp * 4 * mr, 60)
        ticks_edge = u.div_he(th, edge_hz) if edge_hz > 0 else 0
        fit_16b = ticks_edge <= 65535 and edge_hz <= th // 10
        return {
            "task_id": tid,
            "status": "valid",
            "quad_edge_hz": edge_hz,
            "ticks_per_edge": ticks_edge,
            "timer16_ok": fit_16b,
        }

    def fn_render_adc_strap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rv = u.int_in(d["revs"], 2, 16)
        ab = u.int_in(d["adc_bits"], 8, 16)
        gc = u.int_in(d["guard_cnt"], 1, 500)
        if None in (rv, ab, gc) or ab not in (8, 10, 12, 16):
            return u.inv(tid, "bad_input")
        full_scale = (1 << ab) - 1
        step = u.div_he(full_scale, rv)
        usable = step - 2 * gc
        return {
            "task_id": tid,
            "status": "valid",
            "full_scale": full_scale,
            "band_step": step,
            "usable_band": usable,
            "ladder_safe": usable >= 20,
        }

    RENDER_FNS = {
        "sw-fw-eeprom-endian-crc-layout": fn_render_eep_crc,
        "sw-fw-elf-ram-bloat-audit": fn_render_elf_sram,
        "sw-fw-emc-clock-harmonics-table": fn_render_emc_harm,
        "sw-fw-encoder-rpm-timer-calc": fn_render_enc_rpm,
        "sw-fw-hwrev-adc-strap-ladder": fn_render_adc_strap,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "i2c_pullup": "sw-fw-i2c-rise-time-pullup-calc",
        "ihex_srec": "sw-fw-ihex-srec-verify-convert",
        "kicad_erc": "sw-fw-kicad-netlist-erc-audit",
        "ld_overlap": "sw-fw-ld-linker-overlap-audit",
        "ldo_therm": "sw-fw-ldo-dropout-ripple-audit",
    }

    def fn_render_i2c_pullup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        vd = u.int_in(d["vdd_mv"], 1800, 5500)
        cb = u.int_in(d["cbus_pf"], 10, 400)
        tr = u.int_in(d["tr_ns"], 100, 1000)
        if None in (vd, cb, tr):
            return u.inv(tid, "bad_input")
        rp_min = u.div_he((vd - 400) * 1000, 3000)
        rp_max = u.div_he(tr * 1000000, 847 * cb)
        valid_win = rp_min < rp_max
        return {
            "task_id": tid,
            "status": "valid",
            "rp_min_ohm": rp_min,
            "rp_max_ohm": rp_max,
            "window_valid": valid_win,
        }

    def fn_render_ihex_srec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rc = u.int_in(d["records"], 1, 500000)
        bc = u.int_in(d["bad_csum"], 0, 500000)
        gp = u.int_in(d["gaps"], 0, 500000)
        if None in (rc, bc, gp) or bc > rc or gp > rc:
            return u.inv(tid, "bad_input")
        good_r = rc - bc
        good_bps = u.div_he(good_r * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "good_records": good_r,
            "good_bps": good_bps,
            "image_clean": bc == 0 and gp == 0,
        }

    def fn_render_kicad_erc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["netlist_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in s.split(";") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        valid_dirs = {"in", "out", "bi", "pwr_in", "pwr_out", "pas"}
        seen = set()
        one_pin = []
        unpow = []
        out_conf = []
        for row in rows:
            cols = [c.strip() for c in row.split("|")]
            if len(cols) != 4 or cols[0] != "net":
                return u.inv(tid, "bad_input")
            nname, kind, pins_s = cols[1], cols[2], cols[3]
            if not nname or len(nname) > 32 or nname in seen or not all(c.isalnum() or c in "_-+" for c in nname):
                return u.inv(tid, "bad_input")
            if kind not in ("signal", "power"):
                return u.inv(tid, "bad_input")
            seen.add(nname)
            pins = [p.strip() for p in pins_s.split(",") if p.strip()]
            if not pins:
                return u.inv(tid, "bad_input")
            pin_seen = set()
            pwr_in_n = 0
            pwr_out_n = 0
            drv_n = 0
            for ptok in pins:
                if ptok.count("/") != 1:
                    return u.inv(tid, "bad_input")
                rp, pdir = ptok.split("/", 1)
                if rp.count(".") != 1 or pdir not in valid_dirs or rp in pin_seen:
                    return u.inv(tid, "bad_input")
                ref, pnum = rp.split(".", 1)
                if not ref or not pnum or any(c.isspace() for c in ref) or any(c.isspace() for c in pnum):
                    return u.inv(tid, "bad_input")
                pin_seen.add(rp)
                if pdir == "pwr_in":
                    pwr_in_n += 1
                elif pdir == "pwr_out":
                    pwr_out_n += 1
                    drv_n += 1
                elif pdir == "out":
                    drv_n += 1
            if len(pins) == 1:
                one_pin.append(nname)
            if kind == "power" and pwr_in_n >= 1 and pwr_out_n == 0:
                unpow.append(nname)
            if drv_n >= 2:
                out_conf.append(nname)
        one_pin.sort()
        unpow.sort()
        out_conf.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "net_count": len(rows),
            "single_pin_nets": one_pin,
            "unpowered_rails": unpow,
            "output_conflicts": out_conf,
            "erc_pass": len(one_pin) == 0 and len(unpow) == 0 and len(out_conf) == 0,
        }

    def fn_render_ld_overlap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sa = u.int_in(d["start_a"], 0, 4000000000)
        la = u.int_in(d["len_a"], 1, 100000000)
        sb = u.int_in(d["start_b"], 0, 4000000000)
        lb = u.int_in(d["len_b"], 1, 100000000)
        if None in (sa, la, sb, lb):
            return u.inv(tid, "bad_input")
        end_a = sa + la
        end_b = sb + lb
        ovlp_lo = max(sa, sb)
        ovlp_hi = min(end_a, end_b)
        ovlp_b = max(0, ovlp_hi - ovlp_lo)
        return {
            "task_id": tid,
            "status": "valid",
            "overlap_bytes": ovlp_b,
            "regions_disjoint": ovlp_b == 0,
            "aligned_4k": (sa % 4096 == 0) and (sb % 4096 == 0),
        }

    def fn_render_ldo_therm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        vi = u.int_in(d["vin_mv"], 1000, 36000)
        vo = u.int_in(d["vout_mv"], 500, 24000)
        im = u.int_in(d["imax_ma"], 1, 5000)
        dr = u.int_in(d["drop_mv"], 10, 3000)
        if None in (vi, vo, im, dr) or vo >= vi:
            return u.inv(tid, "bad_input")
        headroom = vi - vo
        margin = headroom - dr
        diss_mw = u.div_he(headroom * im, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "headroom_mv": headroom,
            "dropout_margin_mv": margin,
            "diss_mw": diss_mw,
            "ldo_stable": margin >= 0 and diss_mw <= 1000,
        }

    RENDER_FNS = {
        "sw-fw-i2c-rise-time-pullup-calc": fn_render_i2c_pullup,
        "sw-fw-ihex-srec-verify-convert": fn_render_ihex_srec,
        "sw-fw-kicad-netlist-erc-audit": fn_render_kicad_erc,
        "sw-fw-ld-linker-overlap-audit": fn_render_ld_overlap,
        "sw-fw-ldo-dropout-ripple-audit": fn_render_ldo_therm,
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
