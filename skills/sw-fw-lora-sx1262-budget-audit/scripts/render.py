#!/usr/bin/env python3
"""Deterministic renderer for sw-fw-lora-sx1262-budget-audit."""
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
  "sw-fw-lora-sx1262-budget-audit": "sw-fw-lora-sx1262-budget-audit",
  "sw-fw-lorawan-airtime-duty-calc": "sw-fw-lorawan-airtime-duty-calc",
  "sw-fw-matter-cluster-descriptor": "sw-fw-matter-cluster-descriptor",
  "sw-fw-misra-c-safety-lint": "sw-fw-misra-c-safety-lint",
  "sw-fw-mqtt-iot-ram-budget": "sw-fw-mqtt-iot-ram-budget",
  "sw-fw-packed-struct-abi-layout": "sw-fw-packed-struct-abi-layout",
  "sw-fw-pcb-copper-via-stitch-calc": "sw-fw-pcb-copper-via-stitch-calc",
  "sw-fw-pcb-creepage-clearance-calc": "sw-fw-pcb-creepage-clearance-calc",
  "sw-fw-pcb-diffpair-impedance-qa": "sw-fw-pcb-diffpair-impedance-qa",
  "sw-fw-pdm-mic-decimation-calc": "sw-fw-pdm-mic-decimation-calc",
  "sw-fw-pid-q15-fixedpoint-check": "sw-fw-pid-q15-fixedpoint-check",
  "sw-fw-pnp-centroid-rotation-check": "sw-fw-pnp-centroid-rotation-check",
  "sw-fw-power-rail-sequence-dag": "sw-fw-power-rail-sequence-dag",
  "sw-fw-ringbuffer-pow2-audit": "sw-fw-ringbuffer-pow2-audit",
  "sw-fw-rp2040-pio-instr-budget": "sw-fw-rp2040-pio-instr-budget",
  "sw-fw-spi-flash-jedec-sfdp-lint": "sw-fw-spi-flash-jedec-sfdp-lint",
  "sw-fw-static-stack-depth-calc": "sw-fw-static-stack-depth-calc",
  "sw-fw-step-motor-current-vref": "sw-fw-step-motor-current-vref",
  "sw-fw-swd-jtag-header-pinout-qa": "sw-fw-swd-jtag-header-pinout-qa",
  "sw-fw-uart-ring-dma-overflow-calc": "sw-fw-uart-ring-dma-overflow-calc"
}
REQ_FIELDS = {
  "sw-fw-lora-sx1262-budget-audit": [
    "tx_dbm",
    "coax_db",
    "lna_gain_db",
    "lna_nf_db",
    "rx_nf_db",
    "bw_khz",
    "demod_snr_db"
  ],
  "sw-fw-lorawan-airtime-duty-calc": [
    "sf",
    "bw_khz",
    "payload_bytes",
    "cr",
    "header",
    "region"
  ],
  "sw-fw-matter-cluster-descriptor": [
    "endpoint",
    "device_type",
    "clusters",
    "attrs",
    "feature_map"
  ],
  "sw-fw-misra-c-safety-lint": [
    "module",
    "after_init",
    "functions"
  ],
  "sw-fw-mqtt-iot-ram-budget": [
    "topics",
    "max_payload_kb",
    "qos",
    "tls_cipher",
    "sram_kb"
  ],
  "sw-fw-packed-struct-abi-layout": [
    "struct_spec",
    "endian"
  ],
  "sw-fw-pcb-copper-via-stitch-calc": [
    "n",
    "drill_um",
    "plate_um",
    "thick_um",
    "p_mw",
    "r_base_mk",
    "t_amb_c",
    "t_max_c"
  ],
  "sw-fw-pcb-creepage-clearance-calc": [
    "vrms",
    "pd",
    "alt_m",
    "coated"
  ],
  "sw-fw-pcb-diffpair-impedance-qa": [
    "er_x100",
    "h_um",
    "w_um",
    "s_um",
    "t_um",
    "target_ohm",
    "skew_ps"
  ],
  "sw-fw-pdm-mic-decimation-calc": [
    "osr",
    "fs_hz",
    "channels",
    "half_frames",
    "fifo_words"
  ],
  "sw-fw-pid-q15-fixedpoint-check": [
    "kp",
    "ki",
    "kd",
    "ts_ms",
    "out_lim"
  ],
  "sw-fw-pnp-centroid-rotation-check": [
    "fiducials"
  ],
  "sw-fw-power-rail-sequence-dag": [
    "rails"
  ],
  "sw-fw-ringbuffer-pow2-audit": [
    "capacity",
    "atomic_head",
    "atomic_tail",
    "mask_index"
  ],
  "sw-fw-rp2040-pio-instr-budget": [
    "programs"
  ],
  "sw-fw-spi-flash-jedec-sfdp-lint": [
    "capacity_bytes",
    "addr4b",
    "qe_bit",
    "page_size"
  ],
  "sw-fw-static-stack-depth-calc": [
    "stack_limit",
    "main_frames",
    "isr_frames"
  ],
  "sw-fw-step-motor-current-vref": [
    "rsense_mohm",
    "motor_rms_ma",
    "driver_cap_ma"
  ],
  "sw-fw-swd-jtag-header-pinout-qa": [
    "nets",
    "swdio_pull",
    "swclk_pull",
    "nreset_pull"
  ],
  "sw-fw-uart-ring-dma-overflow-calc": [
    "baud",
    "bits_per_byte",
    "task_latency_ms",
    "irq_disable_us",
    "burst_bytes"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-fw-lora-sx1262-budget-audit": [
    "bw_khz",
    "coax_db",
    "demod_snr_db",
    "lna_gain_db",
    "lna_nf_db",
    "rx_nf_db",
    "tx_dbm"
  ],
  "sw-fw-lorawan-airtime-duty-calc": [
    "bw_khz",
    "cr",
    "header",
    "payload_bytes",
    "region",
    "sf"
  ],
  "sw-fw-matter-cluster-descriptor": [
    "attrs",
    "clusters",
    "device_type",
    "endpoint",
    "feature_map"
  ],
  "sw-fw-misra-c-safety-lint": [
    "after_init",
    "functions",
    "module"
  ],
  "sw-fw-mqtt-iot-ram-budget": [
    "max_payload_kb",
    "qos",
    "sram_kb",
    "tls_cipher",
    "topics"
  ],
  "sw-fw-packed-struct-abi-layout": [
    "endian",
    "struct_spec"
  ],
  "sw-fw-pcb-copper-via-stitch-calc": [
    "drill_um",
    "n",
    "p_mw",
    "plate_um",
    "r_base_mk",
    "t_amb_c",
    "t_max_c",
    "thick_um"
  ],
  "sw-fw-pcb-creepage-clearance-calc": [
    "alt_m",
    "coated",
    "pd",
    "vrms"
  ],
  "sw-fw-pcb-diffpair-impedance-qa": [
    "er_x100",
    "h_um",
    "s_um",
    "skew_ps",
    "t_um",
    "target_ohm",
    "w_um"
  ],
  "sw-fw-pdm-mic-decimation-calc": [
    "channels",
    "fifo_words",
    "fs_hz",
    "half_frames",
    "osr"
  ],
  "sw-fw-pid-q15-fixedpoint-check": [
    "err_max",
    "kd",
    "ki",
    "kp",
    "out_lim",
    "ts_ms"
  ],
  "sw-fw-pnp-centroid-rotation-check": [
    "bom",
    "fiducials",
    "placements",
    "placements_csv"
  ],
  "sw-fw-power-rail-sequence-dag": [
    "rails"
  ],
  "sw-fw-ringbuffer-pow2-audit": [
    "atomic_head",
    "atomic_tail",
    "capacity",
    "mask_index"
  ],
  "sw-fw-rp2040-pio-instr-budget": [
    "programs"
  ],
  "sw-fw-spi-flash-jedec-sfdp-lint": [
    "addr4b",
    "capacity_bytes",
    "page_size",
    "qe_bit"
  ],
  "sw-fw-static-stack-depth-calc": [
    "isr_frames",
    "main_frames",
    "stack_limit"
  ],
  "sw-fw-step-motor-current-vref": [
    "driver_cap_ma",
    "motor_rms_ma",
    "rsense_mohm"
  ],
  "sw-fw-swd-jtag-header-pinout-qa": [
    "nets",
    "nreset_pull",
    "swclk_pull",
    "swdio_pull"
  ],
  "sw-fw-uart-ring-dma-overflow-calc": [
    "baud",
    "bits_per_byte",
    "burst_bytes",
    "irq_disable_us",
    "task_latency_ms"
  ]
}.items()}
CSV_MODES = {
  "sw-fw-pnp-centroid-rotation-check": [
    "placements",
    "placements_csv"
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
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_lora(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("tx_dbm", "coax_db", "lna_gain_db", "lna_nf_db", "rx_nf_db", "bw_khz", "demod_snr_db")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        tx = u.int_in(d["tx_dbm"], -30, 30)
        coax = u.int_in(d["coax_db"], 0, 30)
        lg = u.int_in(d["lna_gain_db"], 0, 40)
        lnf = u.int_in(d["lna_nf_db"], 0, 30)
        rnf = u.int_in(d["rx_nf_db"], 0, 30)
        bw = u.int_in(d["bw_khz"], 1, 1000)
        dem = u.int_in(d["demod_snr_db"], -20, 40)
        if None in (tx, coax, lg, lnf, rnf, bw, dem) or bw not in (125, 250, 500):
            return u.inv(tid, "invalid")
        T = (1000000, 1258925, 1584893, 1995262, 2511886, 3162278, 3981072, 5011872, 6309573, 7943282)
        f1 = T[lnf % 10] * (10 ** (lnf // 10))
        f2 = T[rnf % 10] * (10 ** (rnf // 10))
        g1 = T[lg % 10] * (10 ** (lg // 10))
        ftot = f1 + u.div_he((f2 - 1000000) * 1000000, g1)
        best = None
        nf = 0
        for k in range(61):
            fs = T[k % 10] * (10 ** (k // 10))
            diff = fs - ftot
            if diff < 0:
                diff = -diff
            if best is None or diff < best:
                best = diff
                nf = k
        base = -123 if bw == 125 else (-120 if bw == 250 else -117)
        floor = base + nf
        snr = tx - coax - floor
        return {"task_id": tid, "status": "valid", "nf_db": nf, "floor_dbm": floor, "rx_snr_db": snr, "margin_db": snr - dem}

    def fn_render_lorawan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("sf", "bw_khz", "payload_bytes", "cr", "header", "region")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        sf = u.int_in(d["sf"], 7, 12)
        bw = u.int_in(d["bw_khz"], 1, 1000)
        pl = u.int_in(d["payload_bytes"], 0, 255)
        cr = u.int_in(d["cr"], 1, 4)
        ih = u.int_in(d["header"], 0, 1)
        reg = u.str_id(d["region"])
        if None in (sf, bw, pl, cr, ih, reg) or bw not in (125, 250, 500) or reg not in ("EU868", "US915", "AS923"):
            return u.inv(tid, "invalid")
        if reg == "US915" and not (7 <= sf <= 10):
            return u.inv(tid, "invalid")
        if reg == "US915":
            max_pl = {7: 242, 8: 125, 9: 53, 10: 11}[sf]
        else:
            max_pl = {7: 222, 8: 222, 9: 115, 10: 51, 11: 51, 12: 51}[sf]
        tsym = (1 << sf) * 1000 // bw
        de = 1 if (sf >= 11 and bw == 125) else 0
        num = 8 * pl - 4 * sf + 28 + 16 - 20 * ih
        den = 4 * (sf - 2 * de)
        blocks = (num + den - 1) // den
        if blocks < 0:
            blocks = 0
        nsym = 8 + blocks * (cr + 4)
        toa_us = u.div_he(49 * tsym, 4) + nsym * tsym
        return {
            "task_id": tid,
            "status": "valid",
            "sym_us": tsym,
            "toa_us": toa_us,
            "toa_ms": u.div_he(toa_us, 1000),
            "tx_interval_ms": u.div_he(toa_us * 100, 1000),
            "tx_interval_s": u.div_he(toa_us * 100, 1000000),
            "max_payload_bytes": max_pl,
            "fits": pl <= max_pl,
        }

    def fn_render_matter(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("endpoint", "device_type", "clusters", "attrs", "feature_map")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        ep = u.int_in(d["endpoint"], 0, 65535)
        dt = u.str_id(d["device_type"])
        fm = u.int_in(d["feature_map"], 0, 4294967295)
        if ep is None or dt is None or fm is None:
            return u.inv(tid, "invalid")
        if dt == "on_off_light":
            need_c = 0x0006
            mask = 0x0003
        elif dt == "temp_sensor":
            need_c = 0x0402
            mask = 0x0001
        elif dt == "door_lock":
            need_c = 0x0101
            mask = 0x0005
        else:
            return u.inv(tid, "invalid")
        cset = set()
        aset = set()
        for key, dest in (("clusters", cset), ("attrs", aset)):
            lst = d[key]
            if not isinstance(lst, list) or len(lst) > 64:
                return u.inv(tid, "invalid")
            for x in lst:
                if not isinstance(x, str) or len(x) < 3 or len(x) > 10 or x[:2].lower() != "0x":
                    return u.inv(tid, "invalid")
                h = x[2:]
                if len(h) < 1 or len(h) > 8 or any(ch not in "0123456789abcdefABCDEF" for ch in h):
                    return u.inv(tid, "invalid")
                dest.add(int(h, 16))
        clusters_ok = (0x001D in cset) and (0x0028 in cset) and (need_c in cset)
        attrs_ok = {0x0000, 0x0001, 0x0002, 0x0003}.issubset(aset)
        feature_ok = (fm & mask) == mask
        return {
            "task_id": tid,
            "status": "valid",
            "cluster_count": len(cset),
            "attr_count": len(aset),
            "clusters_ok": clusters_ok,
            "attrs_ok": attrs_ok,
            "feature_ok": feature_ok,
        }

    def fn_render_misra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("module", "after_init", "functions")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        mod = u.str_id(d["module"])
        ai = u.int_in(d["after_init"], 0, 1)
        if mod is None or ai is None:
            return u.inv(tid, "invalid")
        funcs = d["functions"]
        if not isinstance(funcs, list) or len(funcs) > 64:
            return u.inv(tid, "invalid")
        graph = {}
        alloc_tot = 0
        ub_tot = 0
        nar_tot = 0
        for item in funcs:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid")
            name = u.str_id(item.get("name"))
            calls_raw = item.get("calls")
            if name is None or name in graph or not isinstance(calls_raw, list) or len(calls_raw) > 64:
                return u.inv(tid, "invalid")
            cs = set()
            for c in calls_raw:
                v = u.str_id(c)
                if v is None:
                    return u.inv(tid, "invalid")
                cs.add(v)
            al = u.int_in(item.get("alloc"), 0, 1000)
            ub = u.int_in(item.get("unbraced"), 0, 10000)
            nar = u.int_in(item.get("nar"), 0, 10000)
            if al is None or ub is None or nar is None:
                return u.inv(tid, "invalid")
            graph[name] = cs
            alloc_tot += al
            ub_tot += ub
            nar_tot += nar
        rec = 0
        for name, cs in graph.items():
            seen = set()
            stack = list(cs)
            while stack:
                cur = stack.pop()
                if cur in seen:
                    continue
                seen.add(cur)
                nxt = graph.get(cur)
                if nxt:
                    stack.extend(nxt)
            if name in seen:
                rec += 1
        heap = alloc_tot if ai == 1 else 0
        ok = heap == 0 and rec == 0 and ub_tot == 0 and nar_tot == 0
        return {
            "task_id": tid,
            "status": "valid",
            "heap_after_init": heap,
            "recursive_fns": rec,
            "unbraced": ub_tot,
            "narrowing": nar_tot,
            "misra_ok": ok,
        }

    def fn_render_mqtt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("topics", "max_payload_kb", "qos", "tls_cipher", "sram_kb")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        topics = d["topics"]
        mp = u.int_in(d["max_payload_kb"], 1, 64)
        qos = u.int_in(d["qos"], 0, 2)
        tls = u.str_id(d["tls_cipher"])
        sram_kb = u.int_in(d["sram_kb"], 1, 1024)
        if not isinstance(topics, list) or len(topics) > 64 or mp is None or qos is None or tls is None or sram_kb is None:
            return u.inv(tid, "invalid")
        tls_map = {"CCM_8": 2048, "CCM": 4096, "GCM256": 8192}
        if tls not in tls_map:
            return u.inv(tid, "invalid")
        topic_bytes = 0
        for t in topics:
            if not isinstance(t, str) or not t or len(t) > 128 or not t.isascii():
                return u.inv(tid, "invalid")
            topic_bytes += len(t) + 1 + 16
        pl = mp * 1024
        tx = pl + 64
        rx = pl + 64
        if qos == 0:
            qos_bytes = 0
        elif qos == 1:
            qos_bytes = pl + 16
        else:
            qos_bytes = 2 * (pl + 16)
        tls_bytes = tls_map[tls]
        total = topic_bytes + tx + rx + qos_bytes + tls_bytes
        sram = sram_kb * 1024
        return {
            "task_id": tid,
            "status": "valid",
            "topic_bytes": topic_bytes,
            "tls_bytes": tls_bytes,
            "tx_bytes": tx,
            "rx_bytes": rx,
            "qos_bytes": qos_bytes,
            "total_bytes": total,
            "sram_bytes": sram,
            "fits": total <= sram,
        }

    RENDER_FNS = {
        "sw-fw-lora-sx1262-budget-audit": fn_render_lora,
        "sw-fw-lorawan-airtime-duty-calc": fn_render_lorawan,
        "sw-fw-matter-cluster-descriptor": fn_render_matter,
        "sw-fw-misra-c-safety-lint": fn_render_misra,
        "sw-fw-mqtt-iot-ram-budget": fn_render_mqtt,
    }
    return RENDER_FNS


def _init_b1():
    import math

    def fn_render_packed(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("struct_spec", "endian")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        spec = d.get("struct_spec")
        endian = d.get("endian")
        if not isinstance(spec, str) or not (1 <= len(spec) <= 200):
            return u.inv(tid, "bad_spec")
        if not isinstance(endian, str) or endian not in ("le", "be"):
            return u.inv(tid, "bad_endian")
        tokens = spec.split(";")
        if len(tokens) > 64 or any(t == "" for t in tokens):
            return u.inv(tid, "bad_spec")
        sizes = {"u8": 1, "u16": 2, "u32": 4, "u64": 8}
        cur = 0
        bit = 0
        names = set()
        entries = []
        unaligned = 0
        for tok in tokens:
            parts = tok.split(":")
            if len(parts) != 2:
                return u.inv(tid, "bad_spec")
            typ, name = parts[0], parts[1]
            if not name or len(name) > 24 or not all(c.isalnum() or c == "_" for c in name):
                return u.inv(tid, "bad_spec")
            if name in names:
                return u.inv(tid, "bad_spec")
            names.add(name)
            if typ in sizes:
                if bit:
                    cur += 1
                    bit = 0
                size = sizes[typ]
                off = cur
                mis = size > 1 and off % size != 0
                if mis:
                    unaligned += 1
                entries.append({"name": name, "offset": off, "size": size, "bit": -1, "misaligned": mis})
                cur += size
            elif typ.startswith("b") and len(typ) <= 3 and typ[1:].isdigit():
                nb = int(typ[1:])
                if not (1 <= nb <= 8):
                    return u.inv(tid, "bad_spec")
                off = cur
                b = bit
                if b + nb > 8:
                    cur += 1
                    off = cur
                    b = 0
                entries.append({"name": name, "offset": off, "size": 0, "bit": b, "misaligned": False})
                bit = b + nb
                if bit == 8:
                    cur += 1
                    bit = 0
            else:
                return u.inv(tid, "bad_spec")
            if cur > 4096:
                return u.inv(tid, "bad_spec")
        total = cur + (1 if bit else 0)
        return {"task_id": tid, "status": "valid", "sizeof": total, "field_count": len(entries),
                "unaligned_count": unaligned, "all_aligned": unaligned == 0, "endian": endian, "layout": entries}

    def fn_render_via(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("n", "drill_um", "plate_um", "thick_um", "p_mw", "r_base_mk", "t_amb_c", "t_max_c")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        n = u.int_in(d.get("n"), 1, 4096)
        drill = u.int_in(d.get("drill_um"), 50, 10000)
        plate = u.int_in(d.get("plate_um"), 1, 500)
        thick = u.int_in(d.get("thick_um"), 100, 20000)
        p_mw = u.int_in(d.get("p_mw"), 0, 1000000)
        r_base = u.int_in(d.get("r_base_mk"), 0, 1000000)
        t_amb = u.int_in(d.get("t_amb_c"), -60, 200)
        t_max = u.int_in(d.get("t_max_c"), -60, 300)
        if None in (n, drill, plate, thick, p_mw, r_base, t_amb, t_max):
            return u.inv(tid, "bad_field")
        if 2 * plate >= drill:
            return u.inv(tid, "bad_geometry")
        diff = drill * drill - (drill - 2 * plate) * (drill - 2 * plate)
        num = thick * 452_000_000_000
        den = 136_675 * diff
        r_via = u.div_he(num, den)
        r_arr = u.div_he(num, den * n)
        r_tot = r_base + r_arr
        tj = t_amb + u.div_he(p_mw * r_tot, 1_000_000)
        return {"task_id": tid, "status": "valid", "r_via_mk": r_via, "r_array_mk": r_arr,
                "r_total_mk": r_tot, "tj_c": tj, "margin_c": t_max - tj, "under_limit": tj <= t_max}

    def fn_render_spacing(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("vrms", "pd", "alt_m", "coated")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        vrms = u.int_in(d.get("vrms"), 1, 1000)
        pd = u.int_in(d.get("pd"), 1, 4)
        alt = u.int_in(d.get("alt_m"), 0, 5000)
        coated = d.get("coated")
        if vrms is None or pd is None or alt is None or not isinstance(coated, bool):
            return u.inv(tid, "bad_field")
        base = 100 + 10 * max(0, vrms - 30)
        clearance = u.div_he(base * 2, 3) if coated else base
        pd_pct = (0, 80, 100, 125, 160)[pd]
        if alt <= 2000:
            alt_pct = 100
        elif alt <= 3000:
            alt_pct = 125
        else:
            alt_pct = 150
        creepage = u.div_he(base * pd_pct * alt_pct, 10000)
        return {"task_id": tid, "status": "valid", "clearance_um": clearance, "creepage_um": creepage,
                "coated": coated, "pd": pd, "ok": creepage >= clearance}

    def fn_render_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("er_x100", "h_um", "w_um", "s_um", "t_um", "target_ohm", "skew_ps")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        er = u.int_in(d.get("er_x100"), 100, 2000)
        h = u.int_in(d.get("h_um"), 20, 5000)
        w = u.int_in(d.get("w_um"), 10, 5000)
        s = u.int_in(d.get("s_um"), 10, 5000)
        t = u.int_in(d.get("t_um"), 1, 200)
        tgt = u.int_in(d.get("target_ohm"), 90, 100)
        skew = u.int_in(d.get("skew_ps"), 0, 1000)
        if None in (er, h, w, s, t, tgt, skew) or tgt not in (90, 100):
            return u.inv(tid, "bad_field")
        import math as _m
        sq10 = _m.isqrt(er)
        if sq10 < 1:
            return u.inv(tid, "bad_field")
        w_eff = w + t
        z0 = u.div_he(3_770_000 * h, sq10 * w_eff)
        c_pct = u.div_he(s * 100, s + 2 * h)
        factor_pct = 100 - u.div_he(48 * c_pct, 100)
        zdiff = u.div_he(2 * z0 * factor_pct, 100)
        tgt_mohm = tgt * 1000
        tol = u.div_he(tgt_mohm, 10)
        within_z = abs(zdiff - tgt_mohm) <= tol
        within_s = skew <= 10
        return {"task_id": tid, "status": "valid", "z0_mohm": z0, "zdiff_mohm": zdiff,
                "target_mohm": tgt_mohm, "err_mohm": zdiff - tgt_mohm,
                "within_impedance": within_z, "within_skew": within_s, "ok": within_z and within_s}

    def fn_render_pdm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("osr", "fs_hz", "channels", "half_frames", "fifo_words")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        osr = u.int_in(d.get("osr"), 2, 4096)
        fs = u.int_in(d.get("fs_hz"), 8000, 192000)
        ch = u.int_in(d.get("channels"), 1, 8)
        hf = u.int_in(d.get("half_frames"), 1, 100000)
        fw = u.int_in(d.get("fifo_words"), 1, 1000000)
        if None in (osr, fs, ch, hf, fw):
            return u.inv(tid, "bad_field")
        clk = osr * fs
        pcm = u.div_he(clk, osr)
        need = 2 * hf * ch
        irq_mhz = u.div_he(fs * 1000, hf)
        clk_ok = 1_000_000 <= clk <= 3_250_000
        fifo_ok = need <= fw
        return {"task_id": tid, "status": "valid", "pdm_clk_hz": clk, "pcm_hz": pcm,
                "clk_ok": clk_ok, "fifo_words_needed": need, "fifo_ok": fifo_ok,
                "irq_mhz": irq_mhz, "ok": clk_ok and fifo_ok and pcm == fs}

    RENDER_FNS = {
        "sw-fw-packed-struct-abi-layout": fn_render_packed,
        "sw-fw-pcb-copper-via-stitch-calc": fn_render_via,
        "sw-fw-pcb-creepage-clearance-calc": fn_render_spacing,
        "sw-fw-pcb-diffpair-impedance-qa": fn_render_diff,
        "sw-fw-pdm-mic-decimation-calc": fn_render_pdm,
    }

    def _v_packed(spec, endian):
        return {"struct_spec": spec, "endian": endian}

    def _v_via(n, dr, pl, th, pm, rb, ta, tm):
        return {"n": n, "drill_um": dr, "plate_um": pl, "thick_um": th,
                "p_mw": pm, "r_base_mk": rb, "t_amb_c": ta, "t_max_c": tm}

    def _v_sp(v, pd, alt, cov):
        return {"vrms": v, "pd": pd, "alt_m": alt, "coated": cov}

    def _v_df(er, h, w, s, t, tgt, sk):
        return {"er_x100": er, "h_um": h, "w_um": w, "s_um": s,
                "t_um": t, "target_ohm": tgt, "skew_ps": sk}

    def _v_pdm(osr, fs, ch, hf, fw):
        return {"osr": osr, "fs_hz": fs, "channels": ch, "half_frames": hf, "fifo_words": fw}
    return RENDER_FNS


def _init_b2():
    def fn_render_pid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("kp", "ki", "kd", "ts_ms", "out_lim") if k not in d]
        if missing:
            return u.need(tid, missing)

        def dec_q15(v):
            if not isinstance(v, str) or len(v) > 24:
                return None
            s = v
            neg = False
            if s and s[0] in "+-":
                neg = s[0] == "-"
                s = s[1:]
            if not s or s.count(".") > 1:
                return None
            if "." in s:
                ip, fp = s.split(".")
            else:
                ip, fp = s, ""
            if not ip or not all("0" <= c <= "9" for c in ip):
                return None
            if fp and (len(fp) > 6 or not all("0" <= c <= "9" for c in fp)):
                return None
            frac = int((fp + "000000")[:6])
            num = int(ip) * 1000000 + frac
            if neg:
                num = -num
            q = u.div_he(num * 32768, 1000000)
            if q < -32768 or q > 32767:
                return None
            return q

        kp = dec_q15(d.get("kp"))
        ki = dec_q15(d.get("ki"))
        kd = dec_q15(d.get("kd"))
        if kp is None or ki is None or kd is None:
            return u.inv(tid, "bad_gain")
        ts = u.int_in(d.get("ts_ms"), 1, 60000)
        lim = u.int_in(d.get("out_lim"), 1, 32767)
        if ts is None or lim is None:
            return u.inv(tid, "bad_int")
        err = u.int_in(d.get("err_max", 32768), 1, 32768)
        if err is None:
            return u.inv(tid, "bad_int")
        acc = (abs(kp) + abs(ki) + abs(kd)) * err
        if acc > (1 << 63) - 1:
            return u.inv(tid, "overflow")
        return {"task_id": tid, "status": "valid", "kp_q15": kp, "ki_q15": ki,
                "kd_q15": kd, "ts_ms": ts, "accum_max": acc, "fits_int64": True}

    def fn_render_pnp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "fiducials" not in d:
            return u.need(tid, ["fiducials"])
        fid = u.int_in(d.get("fiducials"), 0, 100)
        if fid is None or fid < 3:
            return u.inv(tid, "bad_fiducials")
        rows = []
        if "placements_csv" in d and d.get("placements_csv") is not None:
            raw = d.get("placements_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            hdr = ("ref", "rot", "zero", "place")
            parsed = u.parse_csv(raw, hdr, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            first = True
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_csv")
                if first and tuple(row) == hdr:
                    first = False
                    continue
                first = False
                ref = u.str_id(row[0], cap=40)
                rot = u.csv_int(row[1], -3600, 3600)
                zero = u.csv_int(row[2], -3600, 3600)
                place = u.csv_bool(row[3])
                if ref is None or rot is None or zero is None or place is None:
                    return u.inv(tid, "bad_row")
                rows.append((ref, rot, zero, place))
        elif "placements" in d and d.get("placements") is not None:
            pl = d.get("placements")
            if not isinstance(pl, list):
                return u.inv(tid, "bad_placements")
            for it in pl:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                ref = u.str_id(it.get("ref"), cap=40)
                rot = u.int_in(it.get("rot"), -3600, 3600)
                zero = u.int_in(it.get("zero", 0), -3600, 3600)
                place = it.get("place", True)
                if ref is None or rot is None or zero is None or not isinstance(place, bool):
                    return u.inv(tid, "bad_row")
                rows.append((ref, rot, zero, place))
        else:
            return u.need(tid, ["placements_csv"])
        seen = set()
        rsum = 0
        placed = 0
        for ref, rot, zero, place in rows:
            if ref in seen:
                return u.inv(tid, "bad_duplicates")
            seen.add(ref)
            rsum += (rot - zero) % 360
            if place:
                placed += 1
        bom = d.get("bom")
        if bom is not None:
            if not isinstance(bom, list):
                return u.inv(tid, "bad_bom")
            bset = set()
            for b in bom:
                bs = u.str_id(b, cap=40)
                if bs is None or bs in bset:
                    return u.inv(tid, "bad_bom")
                bset.add(bs)
            if bset != seen:
                return u.inv(tid, "bad_bom")
        return {"task_id": tid, "status": "valid", "count": len(rows),
                "placed": placed, "fiducials": fid, "rot_sum": rsum}

    def fn_render_rail(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "rails" not in d:
            return u.need(tid, ["rails"])
        rails = d.get("rails")
        if not isinstance(rails, list) or len(rails) == 0 or len(rails) > 64:
            return u.inv(tid, "bad_rails")
        info = {}
        for r in rails:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_rails")
            rid = u.str_id(r.get("id"), cap=40)
            if rid is None or rid in info:
                return u.inv(tid, "bad_id")
            after = r.get("after", "")
            if after is None:
                after = ""
            if not isinstance(after, str) or len(after) > 40:
                return u.inv(tid, "bad_after")
            delay = u.int_in(r.get("delay_ms"), 0, 1000000)
            if delay is None:
                return u.inv(tid, "bad_delay")
            back = r.get("backdrive", False)
            if not isinstance(back, bool):
                return u.inv(tid, "bad_flag")
            if back:
                return u.inv(tid, "backdrive")
            info[rid] = (after, delay)
        starts = {}
        state = {}
        for rid in info:
            if state.get(rid, 0) == 2:
                continue
            chain = []
            cur = rid
            while cur:
                st = state.get(cur, 0)
                if st == 1:
                    return u.inv(tid, "cycle")
                if st == 2:
                    break
                state[cur] = 1
                chain.append(cur)
                nxt = info[cur][0]
                if nxt and nxt not in info:
                    return u.inv(tid, "missing_parent")
                cur = nxt
            while chain:
                node = chain.pop()
                aft, delay = info[node]
                starts[node] = (starts[aft] if aft else 0) + delay
                state[node] = 2
        return {"task_id": tid, "status": "valid", "rail_count": len(info),
                "max_start_ms": max(starts.values()) if starts else 0, "acyclic": True}

    def fn_render_rb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("capacity", "atomic_head", "atomic_tail", "mask_index")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        cap = u.int_in(d.get("capacity"), 2, 1 << 24)
        if cap is None or (cap & (cap - 1)) != 0:
            return u.inv(tid, "bad_capacity")
        ah = d.get("atomic_head")
        at = d.get("atomic_tail")
        mi = d.get("mask_index")
        if not isinstance(ah, bool) or not isinstance(at, bool) or not isinstance(mi, bool):
            return u.inv(tid, "bad_flag")
        if not ah or not at:
            return u.inv(tid, "bad_barrier")
        if not mi:
            return u.inv(tid, "bad_mask")
        return {"task_id": tid, "status": "valid", "capacity": cap,
                "mask": cap - 1, "depth": cap - 1, "pow2": True}

    def fn_render_pio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "programs" not in d:
            return u.need(tid, ["programs"])
        progs = d.get("programs")
        if not isinstance(progs, list) or len(progs) == 0 or len(progs) > 4:
            return u.inv(tid, "bad_programs")
        total = 0
        used = 0
        for p in progs:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_program")
            n = u.int_in(p.get("instr"), 1, 32)
            pm = u.int_in(p.get("pin_mask"), 0, (1 << 30) - 1)
            if n is None or pm is None:
                return u.inv(tid, "bad_program")
            jumps = p.get("jumps", [])
            if not isinstance(jumps, list) or len(jumps) > 32:
                return u.inv(tid, "bad_jump")
            for j in jumps:
                if u.int_in(j, 0, n - 1) is None:
                    return u.inv(tid, "bad_jump")
            total += n
            if total > 32:
                return u.inv(tid, "instr_budget")
            if used & pm:
                return u.inv(tid, "pin_conflict")
            used |= pm
        return {"task_id": tid, "status": "valid", "total_instr": total,
                "sm_count": len(progs), "pins_used": bin(used).count("1")}

    RENDER_FNS = {
        "sw-fw-pid-q15-fixedpoint-check": fn_render_pid,
        "sw-fw-pnp-centroid-rotation-check": fn_render_pnp,
        "sw-fw-power-rail-sequence-dag": fn_render_rail,
        "sw-fw-ringbuffer-pow2-audit": fn_render_rb,
        "sw-fw-rp2040-pio-instr-budget": fn_render_pio,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_spi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("capacity_bytes", "addr4b", "qe_bit", "page_size")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        cap = u.int_in(d.get("capacity_bytes"), 256, 1099511627776)
        qe = u.int_in(d.get("qe_bit"), 0, 7)
        page = u.int_in(d.get("page_size"), 1, 65536)
        addr4b = d.get("addr4b")
        if cap is None or qe is None or page is None or type(addr4b) is not bool:
            return u.inv(tid, "bad_value")
        pow2 = (cap & (cap - 1)) == 0
        over16 = cap > 16777216
        addr_ok = (not over16) or addr4b
        page_ok = page == 256
        qe_ok = qe == 1
        mib = u.div_he(cap, 1048576)
        ok = pow2 and addr_ok and page_ok and qe_ok
        return {"task_id": tid, "status": "valid", "capacity_pow2": pow2, "over_16mb": over16,
                "addr4b_ok": addr_ok, "page_256_ok": page_ok, "qe_bit_ok": qe_ok,
                "capacity_mib": mib, "ok": ok}

    def fn_render_stack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("stack_limit", "main_frames", "isr_frames")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        limit = u.int_in(d.get("stack_limit"), 16, 1000000000)
        main = d.get("main_frames")
        isr = d.get("isr_frames")
        if limit is None or not isinstance(main, list) or not isinstance(isr, list):
            return u.inv(tid, "bad_value")
        if len(main) < 1 or len(main) > 64 or len(isr) > 32:
            return u.inv(tid, "bad_value")
        main_sum = 0
        for e in main:
            x = u.int_in(e, 0, 100000)
            if x is None:
                return u.inv(tid, "bad_value")
            main_sum += x
        isr_sum = 0
        for e in isr:
            x = u.int_in(e, 0, 100000)
            if x is None:
                return u.inv(tid, "bad_value")
            isr_sum += x
        total = main_sum + isr_sum
        within = total < limit
        margin = limit - total
        return {"task_id": tid, "status": "valid", "main_bytes": main_sum, "isr_bytes": isr_sum,
                "worst_case_bytes": total, "margin_bytes": margin, "within_limit": within, "ok": within}

    def fn_render_motor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("rsense_mohm", "motor_rms_ma", "driver_cap_ma")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        rs = u.int_in(d.get("rsense_mohm"), 1, 10000)
        rms = u.int_in(d.get("motor_rms_ma"), 1, 200000)
        cap = u.int_in(d.get("driver_cap_ma"), 1, 200000)
        if rs is None or rms is None or cap is None:
            return u.inv(tid, "bad_value")
        peak = u.div_he(rms * 1414, 1000)
        vref_uv = peak * 8 * rs
        vref_mv = u.div_he(vref_uv, 1000)
        within = peak <= cap
        eff = peak if within else cap
        p_nw = rms * rms * rs
        p_mw = u.div_he(p_nw, 1000000)
        return {"task_id": tid, "status": "valid", "peak_ma": peak, "vref_uv": vref_uv,
                "vref_mv": vref_mv, "within_cap": within, "effective_peak_ma": eff,
                "rsense_power_nw": p_nw, "rsense_power_mw": p_mw, "ok": within}

    def fn_render_swd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("nets", "swdio_pull", "swclk_pull", "nreset_pull")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        nets_raw = d.get("nets")
        sp = d.get("swdio_pull")
        cp = d.get("swclk_pull")
        rp = d.get("nreset_pull")
        if type(nets_raw) is not str or not nets_raw or len(nets_raw) > 200:
            return u.inv(tid, "bad_value")
        if type(sp) is not str or type(cp) is not str or type(rp) is not str:
            return u.inv(tid, "bad_value")
        if sp not in ("up", "down", "none") or cp not in ("up", "down", "none") or rp not in ("up", "down", "none"):
            return u.inv(tid, "bad_value")
        parts = [p.strip() for p in nets_raw.split(",")]
        if len(parts) != 10:
            return u.inv(tid, "bad_value")
        expected = ["VTref", "SWDIO", "GND", "SWCLK", "GND", "SWO", "KEY", "NC", "GNDDetect", "nRESET"]
        mismatch = 0
        for a, b in zip(parts, expected):
            if a != b:
                mismatch += 1
        bijection_ok = mismatch == 0
        vtref_ok = parts[0] == "VTref"
        swdio_ok = parts[1] == "SWDIO"
        swclk_ok = parts[3] == "SWCLK"
        gnd_ok = parts[2] == "GND" and parts[4] == "GND"
        nreset_ok = parts[9] == "nRESET"
        straps_ok = sp == "up" and cp == "down" and rp == "up"
        ok = bijection_ok and straps_ok
        return {"task_id": tid, "status": "valid", "bijection_ok": bijection_ok,
                "mismatch_count": mismatch, "vtref_ok": vtref_ok, "swdio_ok": swdio_ok,
                "swclk_ok": swclk_ok, "gnd_ok": gnd_ok, "nreset_ok": nreset_ok,
                "straps_ok": straps_ok, "ok": ok}

    def fn_render_uart(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("baud", "bits_per_byte", "task_latency_ms", "irq_disable_us", "burst_bytes")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        baud = u.int_in(d.get("baud"), 300, 20000000)
        bpb = u.int_in(d.get("bits_per_byte"), 5, 12)
        lat = u.int_in(d.get("task_latency_ms"), 0, 100000)
        irq = u.int_in(d.get("irq_disable_us"), 0, 10000000)
        burst = u.int_in(d.get("burst_bytes"), 0, 1000000)
        if baud is None or bpb is None or lat is None or irq is None or burst is None:
            return u.inv(tid, "bad_value")
        total_us = lat * 1000 + irq
        num = baud * total_us
        den = bpb * 1000000
        wire = (num + den - 1) // den
        worst = wire + burst
        ring = 1 if worst <= 1 else (1 << ((worst - 1).bit_length()))
        ring_pow2 = (ring & (ring - 1)) == 0
        return {"task_id": tid, "status": "valid", "total_window_us": total_us, "wire_bytes": wire,
                "worst_bytes": worst, "required_ring_bytes": ring, "ring_is_pow2": ring_pow2,
                "ok": ring >= worst}

    RENDER_FNS = {
        "sw-fw-spi-flash-jedec-sfdp-lint": fn_render_spi,
        "sw-fw-static-stack-depth-calc": fn_render_stack,
        "sw-fw-step-motor-current-vref": fn_render_motor,
        "sw-fw-swd-jtag-header-pinout-qa": fn_render_swd,
        "sw-fw-uart-ring-dma-overflow-calc": fn_render_uart,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
