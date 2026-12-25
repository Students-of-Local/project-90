#!/usr/bin/env python3
"""Clean-room independent verifier for sw-fw-c-header-abi-size-asserts."""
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

    def fn_check_abi_size(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw_b = u.int_in(d["payload_b"], 1, 65536)
        aln_b = u.int_in(d["align_b"], 1, 64)
        exp_b = u.int_in(d["wire_b"], 1, 65536)
        if any(v is None for v in (raw_b, aln_b, exp_b)) or aln_b & (aln_b - 1) != 0:
            return u.inv(tid, "bad_input")
        rem = raw_b % aln_b
        pad = 0 if rem == 0 else aln_b - rem
        tot = raw_b + pad
        ok_abi = tot == exp_b
        return {
            "task_id": tid,
            "status": "valid",
            "padded_bytes": tot,
            "pad_bytes": pad,
            "abi_match": ok_abi,
        }

    def fn_check_canfd_btr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        f_khz = u.int_in(d["clk_khz"], 1000, 160000)
        bps_k = u.int_in(d["bitrate"], 10, 8000)
        psc = u.int_in(d["prescaler"], 1, 256)
        if any(v is None for v in (f_khz, bps_k, psc)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        ntq = rhe(f_khz, bps_k * psc)
        s1 = rhe(ntq * 8, 10) - 1 if ntq >= 4 else 0
        s2 = (ntq - s1 - 1) if ntq >= 4 else 0
        sbps = rhe((s1 + 1) * 10000, ntq) if ntq > 0 else 0
        ok_t = (ntq >= 8) and (7500 <= sbps <= 8750)
        return {
            "task_id": tid,
            "status": "valid",
            "tq_total": ntq,
            "tseg1": s1,
            "tseg2": s2,
            "sample_bps": sbps,
            "timing_ok": ok_t,
        }

    def fn_check_can_cobid(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pdo_n = u.int_in(d["pdos"], 1, 256)
        col_n = u.int_in(d["collisions"], 0, 256)
        big_n = u.int_in(d["over_8b"], 0, 256)
        if any(v is None for v in (pdo_n, col_n, big_n)) or col_n > pdo_n or big_n > pdo_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        errs = col_n + big_n
        good = pdo_n - errs if pdo_n > errs else 0
        cbps = rhe(good * 10000, pdo_n)
        return {
            "task_id": tid,
            "status": "valid",
            "fault_count": errs,
            "clean_bps": cbps,
            "eds_pass": errs == 0,
        }

    def fn_check_pll_bounds(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        in_m = u.int_in(d["hse_mhz"], 4, 64)
        div_m = u.int_in(d["pll_m"], 1, 63)
        mul_n = u.int_in(d["pll_n"], 50, 512)
        div_p = u.int_in(d["pll_p"], 2, 16)
        if any(v is None for v in (in_m, div_m, mul_n, div_p)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        vin = rhe(in_m * 1000, div_m)
        vout = rhe(in_m * mul_n, div_m)
        sclk = rhe(vout, div_p)
        ok_p = (1000 <= vin <= 2000) and (192 <= vout <= 432) and (sclk <= 180)
        return {
            "task_id": tid,
            "status": "valid",
            "vco_in_khz": vin,
            "vco_mhz": vout,
            "sysclk_mhz": sclk,
            "pll_in_spec": ok_p,
        }

    def fn_check_svd_bits(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        val = d["svd_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split(";") if x.strip()]
        if len(items) < 2:
            return u.inv(tid, "bad_input")
        hdr = [x.strip() for x in items[0].split("|")]
        if len(hdr) != 2 or not hdr[0].startswith("reg=") or not hdr[1].startswith("width="):
            return u.inv(tid, "bad_input")
        reg = hdr[0][4:].strip()
        rw = u.csv_int(hdr[1][6:].strip(), 8, 32)
        if not reg or not all(ch.isalnum() or ch == "_" for ch in reg) or rw not in (8, 16, 32):
            return u.inv(tid, "bad_input")
        flds = []
        fset = set()
        out_b = []
        defs = []
        for it in items[1:]:
            parts = [p.strip() for p in it.split("|")]
            if len(parts) != 4 or parts[0] != "field":
                return u.inv(tid, "bad_input")
            nm = parts[1]
            lo = u.csv_int(parts[2], 0, 63)
            wd = u.csv_int(parts[3], 1, 32)
            if not nm or nm in fset or not all(ch.isalnum() or ch == "_" for ch in nm) or lo is None or wd is None:
                return u.inv(tid, "bad_input")
            fset.add(nm)
            hi = lo + wd - 1
            flds.append((nm, lo, hi))
            if hi >= rw:
                out_b.append(nm)
            msk = ((1 << wd) - 1) << lo
            defs.append(f"#define {reg}_{nm}_MASK 0x{msk:08X}U")
        hit = set()
        for a in range(len(flds)):
            n1, lo1, hi1 = flds[a]
            for b in range(a + 1, len(flds)):
                n2, lo2, hi2 = flds[b]
                if lo1 <= hi2 and lo2 <= hi1:
                    hit.add(n1)
                    hit.add(n2)
        ov_s = sorted(hit)
        ob_s = sorted(out_b)
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(flds),
            "overlap_fields": ov_s,
            "oob_fields": ob_s,
            "mask_macros": defs,
            "svd_clean": (not ov_s) and (not ob_s),
        }

    CHECK_FNS = {
        "sw-fw-c-header-abi-size-asserts": fn_check_abi_size,
        "sw-fw-canfd-bit-timing-solve": fn_check_canfd_btr,
        "sw-fw-canopen-cobid-audit": fn_check_can_cobid,
        "sw-fw-clock-tree-pll-bounds": fn_check_pll_bounds,
        "sw-fw-cmsis-svd-bitfield-audit": fn_check_svd_bits,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "dac_wave": "sw-fw-dac-wavetable-harmonic",
        "decap_pin": "sw-fw-decoupling-cap-pin-audit",
        "dts_ovl": "sw-fw-devicetree-dts-conflict",
        "dma_align": "sw-fw-dma-cacheline-align-check",
        "dma_arb": "sw-fw-dma-prio-arbiter-audit",
    }

    def fn_check_dac_wave(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bits = u.int_in(d["dac_bits"], 8, 16)
        n_lut = u.int_in(d["lut_len"], 8, 4096)
        f_tmr = u.int_in(d["timer_hz"], 1000, 10000000)
        if any(v is None for v in (bits, n_lut, f_tmr)) or bits not in (8, 12, 16):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        freq = rhe(f_tmr, n_lut)
        snr = 6 * bits + 2
        ok_a = (n_lut >= 16) and (freq <= 20000)
        return {
            "task_id": tid,
            "status": "valid",
            "tone_hz": freq,
            "sqnr_db": snr,
            "audio_ok": ok_a,
        }

    def fn_check_decap_pin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pin_n = u.int_in(d["vdd_pins"], 1, 500)
        cap_n = u.int_in(d["caps_100n"], 0, 500)
        blk_u = u.int_in(d["bulk_uf"], 0, 10000)
        if any(v is None for v in (pin_n, cap_n, blk_u)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        gap = pin_n - cap_n if pin_n > cap_n else 0
        hit = pin_n if cap_n > pin_n else cap_n
        cbps = rhe(hit * 10000, pin_n)
        ok_r = (gap == 0) and (blk_u >= 10)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_caps": gap,
            "cov_bps": cbps,
            "rail_pass": ok_r,
        }

    def fn_check_dts_ovl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        nod_n = u.int_in(d["nodes"], 1, 5000)
        reg_c = u.int_in(d["reg_ovlp"], 0, 5000)
        irq_c = u.int_in(d["irq_dup"], 0, 5000)
        ph_c = u.int_in(d["bad_ph"], 0, 5000)
        if any(v is None for v in (nod_n, reg_c, irq_c, ph_c)) or reg_c > nod_n or irq_c > nod_n or ph_c > nod_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        sum_c = reg_c + irq_c + ph_c
        good = nod_n - sum_c if nod_n > sum_c else 0
        cbps = rhe(good * 10000, nod_n)
        return {
            "task_id": tid,
            "status": "valid",
            "conflict_total": sum_c,
            "clean_bps": cbps,
            "dts_clean": sum_c == 0,
        }

    def fn_check_dma_align(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        addr = u.int_in(d["buf_addr"], 0, 4294967295)
        size = u.int_in(d["buf_len"], 1, 1048576)
        cl_b = u.int_in(d["line_b"], 16, 128)
        if any(v is None for v in (addr, size, cl_b)) or cl_b & (cl_b - 1) != 0:
            return u.inv(tid, "bad_input")
        a_ok = (addr & (cl_b - 1)) == 0
        l_ok = (size & (cl_b - 1)) == 0
        q, r = divmod(size, cl_b)
        cnt = q + (1 if r else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "addr_aligned": a_ok,
            "len_aligned": l_ok,
            "cache_lines": cnt,
            "dma_safe": a_ok and l_ok,
        }

    def fn_check_dma_arb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bus_m = u.int_in(d["ahb_mbps"], 10, 10000)
        pri_m = u.int_in(d["hi_mbps"], 0, 10000)
        low_m = u.int_in(d["lo_mbps"], 0, 10000)
        if any(v is None for v in (bus_m, pri_m, low_m)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        sum_m = pri_m + low_m
        ubps = rhe(sum_m * 10000, bus_m)
        hbps = rhe(pri_m * 10000, bus_m)
        risk = (ubps > 8500) or (hbps > 7000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_mbps": sum_m,
            "util_bps": ubps,
            "hi_prio_bps": hbps,
            "starve_risk": risk,
        }

    CHECK_FNS = {
        "sw-fw-dac-wavetable-harmonic": fn_check_dac_wave,
        "sw-fw-decoupling-cap-pin-audit": fn_check_decap_pin,
        "sw-fw-devicetree-dts-conflict": fn_check_dts_ovl,
        "sw-fw-dma-cacheline-align-check": fn_check_dma_align,
        "sw-fw-dma-prio-arbiter-audit": fn_check_dma_arb,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "eep_crc": "sw-fw-eeprom-endian-crc-layout",
        "elf_sram": "sw-fw-elf-ram-bloat-audit",
        "emc_harm": "sw-fw-emc-clock-harmonics-table",
        "enc_rpm": "sw-fw-encoder-rpm-timer-calc",
        "adc_strap": "sw-fw-hwrev-adc-strap-ladder",
    }

    def fn_check_eep_crc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        dat_b = u.int_in(d["payload_b"], 1, 65536)
        pg_sz = u.int_in(d["page_b"], 16, 512)
        chk_b = u.int_in(d["crc_b"], 2, 4)
        if any(v is None for v in (dat_b, pg_sz, chk_b)) or chk_b not in (2, 4):
            return u.inv(tid, "bad_input")
        tot = dat_b + chk_b + 4
        q, r = divmod(tot, pg_sz)
        n_pg = q + (1 if r > 0 else 0)
        rem = (n_pg * pg_sz) - tot
        return {
            "task_id": tid,
            "status": "valid",
            "record_bytes": tot,
            "pages_used": n_pg,
            "spare_bytes": rem,
            "single_page": n_pg == 1,
        }

    def fn_check_elf_sram(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        val = d["nm_dump"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        ram_k = u.int_in(d["sram_kb"], 4, 4096)
        min_b = u.int_in(d["bloat_min_b"], 64, 65536)
        if ram_k is None or min_b is None:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split(";") if x.strip()]
        if not items:
            return u.inv(tid, "bad_input")
        hexd = "0123456789abcdefABCDEF"
        syms = set()
        used = 0
        big = []
        for it in items:
            parts = [p.strip() for p in it.split("|")]
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            ah, sh, ty, nm = parts
            if len(ah) < 1 or len(ah) > 8 or not all(c in hexd for c in ah):
                return u.inv(tid, "bad_input")
            if len(sh) < 1 or len(sh) > 8 or not all(c in hexd for c in sh):
                return u.inv(tid, "bad_input")
            if ty not in ("B", "b", "D", "d", "R", "r", "T", "t"):
                return u.inv(tid, "bad_input")
            if len(nm) < 1 or len(nm) > 40 or nm in syms or not all(c.isalnum() or c == "_" for c in nm):
                return u.inv(tid, "bad_input")
            syms.add(nm)
            nbytes = int(sh, 16)
            if ty in ("B", "b", "D", "d"):
                used += nbytes
                if nbytes >= min_b:
                    big.append(nm)
        lim = ram_k * 1024
        rem = lim - used
        big_s = sorted(big)
        return {
            "task_id": tid,
            "status": "valid",
            "symbol_count": len(items),
            "ram_bytes": used,
            "free_bytes": rem,
            "bloat_symbols": big_s,
            "ram_healthy": (used <= lim) and (rem * 5 >= lim) and (not big_s),
        }

    def fn_check_emc_harm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        f_mhz = u.int_in(d["clk_mhz"], 1, 500)
        lo_m = u.int_in(d["band_lo"], 30, 1000)
        hi_m = u.int_in(d["band_hi"], 30, 1000)
        if any(v is None for v in (f_mhz, lo_m, hi_m)) or lo_m >= hi_m:
            return u.inv(tid, "bad_input")
        cnt = 0
        for mult in (1, 3, 5, 7, 9):
            if lo_m <= f_mhz * mult <= hi_m:
                cnt += 1
        m3 = 3 * f_mhz
        m5 = 5 * f_mhz
        return {
            "task_id": tid,
            "status": "valid",
            "odd_hits": cnt,
            "harm3_mhz": m3,
            "harm5_mhz": m5,
            "band_clear": cnt == 0,
        }

    def fn_check_enc_rpm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pul_r = u.int_in(d["ppr"], 10, 20000)
        rpm_m = u.int_in(d["max_rpm"], 10, 60000)
        f_clk = u.int_in(d["tmr_hz"], 10000, 200000000)
        if any(v is None for v in (pul_r, rpm_m, f_clk)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        ehz = rhe(4 * pul_r * rpm_m, 60)
        tpe = rhe(f_clk, ehz) if ehz > 0 else 0
        ok16 = (tpe <= 65535) and (ehz * 10 <= f_clk)
        return {
            "task_id": tid,
            "status": "valid",
            "quad_edge_hz": ehz,
            "ticks_per_edge": tpe,
            "timer16_ok": ok16,
        }

    def fn_check_adc_strap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        n_rev = u.int_in(d["revs"], 2, 16)
        bits = u.int_in(d["adc_bits"], 8, 16)
        grd = u.int_in(d["guard_cnt"], 1, 500)
        if any(v is None for v in (n_rev, bits, grd)) or bits not in (8, 10, 12, 16):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        fs = (2 ** bits) - 1
        wid = rhe(fs, n_rev)
        net_w = wid - (2 * grd)
        return {
            "task_id": tid,
            "status": "valid",
            "full_scale": fs,
            "band_step": wid,
            "usable_band": net_w,
            "ladder_safe": net_w >= 20,
        }

    CHECK_FNS = {
        "sw-fw-eeprom-endian-crc-layout": fn_check_eep_crc,
        "sw-fw-elf-ram-bloat-audit": fn_check_elf_sram,
        "sw-fw-emc-clock-harmonics-table": fn_check_emc_harm,
        "sw-fw-encoder-rpm-timer-calc": fn_check_enc_rpm,
        "sw-fw-hwrev-adc-strap-ladder": fn_check_adc_strap,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "i2c_pullup": "sw-fw-i2c-rise-time-pullup-calc",
        "ihex_srec": "sw-fw-ihex-srec-verify-convert",
        "kicad_erc": "sw-fw-kicad-netlist-erc-audit",
        "ld_overlap": "sw-fw-ld-linker-overlap-audit",
        "ldo_therm": "sw-fw-ldo-dropout-ripple-audit",
    }

    def fn_check_i2c_pullup(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        v_mv = u.int_in(d["vdd_mv"], 1800, 5500)
        cap_p = u.int_in(d["cbus_pf"], 10, 400)
        rise_n = u.int_in(d["tr_ns"], 100, 1000)
        if any(v is None for v in (v_mv, cap_p, rise_n)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        r_lo = rhe((v_mv - 400) * 1000, 3000)
        r_hi = rhe(rise_n * 1000000, 847 * cap_p)
        ok_w = r_lo < r_hi
        return {
            "task_id": tid,
            "status": "valid",
            "rp_min_ohm": r_lo,
            "rp_max_ohm": r_hi,
            "window_valid": ok_w,
        }

    def fn_check_ihex_srec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rec_n = u.int_in(d["records"], 1, 500000)
        bad_n = u.int_in(d["bad_csum"], 0, 500000)
        gap_n = u.int_in(d["gaps"], 0, 500000)
        if any(v is None for v in (rec_n, bad_n, gap_n)) or bad_n > rec_n or gap_n > rec_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        ok_r = rec_n - bad_n
        gbps = rhe(ok_r * 10000, rec_n)
        clean = (bad_n == 0) and (gap_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "good_records": ok_r,
            "good_bps": gbps,
            "image_clean": clean,
        }

    def fn_check_kicad_erc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        val = d["netlist_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split(";") if x.strip()]
        if not items:
            return u.inv(tid, "bad_input")
        dirs = ("in", "out", "bi", "pwr_in", "pwr_out", "pas")
        nets = set()
        singles = []
        no_pwr = []
        clashes = []
        for it in items:
            parts = [p.strip() for p in it.split("|")]
            if len(parts) != 4 or parts[0] != "net":
                return u.inv(tid, "bad_input")
            nm, knd, plist = parts[1], parts[2], parts[3]
            if not nm or len(nm) > 32 or nm in nets or not all(c.isalnum() or c in ("_", "-", "+") for c in nm):
                return u.inv(tid, "bad_input")
            if knd not in ("signal", "power"):
                return u.inv(tid, "bad_input")
            nets.add(nm)
            ptoks = [x.strip() for x in plist.split(",") if x.strip()]
            if not ptoks:
                return u.inv(tid, "bad_input")
            used_p = set()
            pi = po = dr = 0
            for pt in ptoks:
                if pt.count("/") != 1:
                    return u.inv(tid, "bad_input")
                loc, drn = pt.split("/", 1)
                if loc.count(".") != 1 or drn not in dirs or loc in used_p:
                    return u.inv(tid, "bad_input")
                a, b = loc.split(".", 1)
                if not a or not b or (" " in a) or (" " in b) or ("\t" in a) or ("\t" in b):
                    return u.inv(tid, "bad_input")
                used_p.add(loc)
                if drn == "pwr_in":
                    pi += 1
                elif drn == "pwr_out":
                    po += 1
                    dr += 1
                elif drn == "out":
                    dr += 1
            if len(ptoks) == 1:
                singles.append(nm)
            if knd == "power" and pi > 0 and po == 0:
                no_pwr.append(nm)
            if dr > 1:
                clashes.append(nm)
        s1 = sorted(singles)
        s2 = sorted(no_pwr)
        s3 = sorted(clashes)
        return {
            "task_id": tid,
            "status": "valid",
            "net_count": len(items),
            "single_pin_nets": s1,
            "unpowered_rails": s2,
            "output_conflicts": s3,
            "erc_pass": (not s1) and (not s2) and (not s3),
        }

    def fn_check_ld_overlap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        a_lo = u.int_in(d["start_a"], 0, 4000000000)
        a_sz = u.int_in(d["len_a"], 1, 100000000)
        b_lo = u.int_in(d["start_b"], 0, 4000000000)
        b_sz = u.int_in(d["len_b"], 1, 100000000)
        if any(v is None for v in (a_lo, a_sz, b_lo, b_sz)):
            return u.inv(tid, "bad_input")
        ea = a_lo + a_sz
        eb = b_lo + b_sz
        lo = a_lo if a_lo >= b_lo else b_lo
        hi = ea if ea <= eb else eb
        ov = hi - lo if hi > lo else 0
        aln = ((a_lo & 4095) == 0) and ((b_lo & 4095) == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "overlap_bytes": ov,
            "regions_disjoint": ov == 0,
            "aligned_4k": aln,
        }

    def fn_check_ldo_therm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        v_in = u.int_in(d["vin_mv"], 1000, 36000)
        v_out = u.int_in(d["vout_mv"], 500, 24000)
        i_ma = u.int_in(d["imax_ma"], 1, 5000)
        v_do = u.int_in(d["drop_mv"], 10, 3000)
        if any(v is None for v in (v_in, v_out, i_ma, v_do)) or v_out >= v_in:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        vd = v_in - v_out
        mrg = vd - v_do
        pwr = rhe(vd * i_ma, 1000)
        ok_l = (mrg >= 0) and (pwr <= 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "headroom_mv": vd,
            "dropout_margin_mv": mrg,
            "diss_mw": pwr,
            "ldo_stable": ok_l,
        }

    CHECK_FNS = {
        "sw-fw-i2c-rise-time-pullup-calc": fn_check_i2c_pullup,
        "sw-fw-ihex-srec-verify-convert": fn_check_ihex_srec,
        "sw-fw-kicad-netlist-erc-audit": fn_check_kicad_erc,
        "sw-fw-ld-linker-overlap-audit": fn_check_ld_overlap,
        "sw-fw-ldo-dropout-ripple-audit": fn_check_ldo_therm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Wire/EEPROM C struct definitions to _Static_assert sizeof & offset checks": "sw-fw-c-header-abi-size-asserts",
  "CAN clock MHz + nominal/data kbps + target 80% sample-point to BTR": "sw-fw-canfd-bit-timing-solve",
  "CANopen EDS/DCF node PDO/SDO mapping to COB-ID collision & 8B audit": "sw-fw-canopen-cobid-audit",
  "HSE MHz + MCU PLL M/N/P/Q/R dividers + datasheet bounds to clock proof": "sw-fw-clock-tree-pll-bounds",
  "CMSIS-SVD XML peripheral registers to bit-overlap & mask header gen": "sw-fw-cmsis-svd-bitfield-audit",
  "DAC bits (8/12/16), LUT length & DMA timer Hz to THD & tone freq math": "sw-fw-dac-wavetable-harmonic",
  "MCU/FPGA datasheet power-pin list vs schematic cap table to gap report": "sw-fw-decoupling-cap-pin-audit",
  "Zephyr/Linux .dts devicetree overlay to reg, IRQ & phandle check": "sw-fw-devicetree-dts-conflict",
  "Cortex-M7/A53 DMA buffer structs & linker attrs to 32-byte align audit": "sw-fw-dma-cacheline-align-check",
  "Concurrent MCU DMA stream channels, bursts & rates to AHB starvation QA": "sw-fw-dma-prio-arbiter-audit",
  "Non-volatile config field schema + EEPROM page bytes to versioned layout": "sw-fw-eeprom-endian-crc-layout",
  "arm-none-eabi-nm -S ELF symbol dump to non-const SRAM array bloat audit": "sw-fw-elf-ram-bloat-audit",
  "Board clock/PWM/DC-DC frequencies MHz to odd-harmonic FCC band hits": "sw-fw-emc-clock-harmonics-table",
  "Quadrature encoder PPR, max RPM & 16/32-bit timer Hz to overflow math": "sw-fw-encoder-rpm-timer-calc",
  "N hardware revisions + 1% resistor ladder + ADC bits to band LUT": "sw-fw-hwrev-adc-strap-ladder",
  "I2C bus capacitance pF, Vdd & speed (100/400/1000kHz) to Rp min/max": "sw-fw-i2c-rise-time-pullup-calc",
  "Intel HEX (.hex) / Motorola S-Record (.srec) dump to checksum & gap JSON": "sw-fw-ihex-srec-verify-convert",
  "KiCad schematic/netlist XML/S-expr to single-pin net & power-rail audit": "sw-fw-kicad-netlist-erc-audit",
  "GNU ld linker script MEMORY blocks to region overlap & align proof": "sw-fw-ld-linker-overlap-audit",
  "LDO V_in_min, V_out, I_max, dropout mV & PSRR to stability & dissipation": "sw-fw-ldo-dropout-ripple-audit"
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
