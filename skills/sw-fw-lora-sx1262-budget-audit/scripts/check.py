#!/usr/bin/env python3
"""Clean-room independent verifier for sw-fw-lora-sx1262-budget-audit."""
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
    def fn_check_lora(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        needed = ("tx_dbm", "coax_db", "lna_gain_db", "lna_nf_db", "rx_nf_db", "bw_khz", "demod_snr_db")
        missing = sorted(k for k in needed if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        tx = u.int_in(d["tx_dbm"], -30, 30)
        coax = u.int_in(d["coax_db"], 0, 30)
        lg = u.int_in(d["lna_gain_db"], 0, 40)
        lnf = u.int_in(d["lna_nf_db"], 0, 30)
        rnf = u.int_in(d["rx_nf_db"], 0, 30)
        bw = u.int_in(d["bw_khz"], 1, 1000)
        dem = u.int_in(d["demod_snr_db"], -20, 40)
        if None in (tx, coax, lg, lnf, rnf, bw, dem) or bw not in (125, 250, 500):
            return u.inv(tid, "invalid")
        tab = (1000000, 1258925, 1584893, 1995262, 2511886, 3162278, 3981072, 5011872, 6309573, 7943282)
        nfl = tab[lnf % 10] * (10 ** (lnf // 10))
        nfr = tab[rnf % 10] * (10 ** (rnf // 10))
        gain = tab[lg % 10] * (10 ** (lg // 10))
        total_nf = nfl + u.div_he((nfr - 1000000) * 1000000, gain)
        chosen = 0
        delta = abs(tab[0] - total_nf)
        for k in range(1, 61):
            cur = tab[k % 10] * (10 ** (k // 10))
            err = cur - total_nf
            if err < 0:
                err = -err
            if err < delta:
                delta = err
                chosen = k
        floor_base = {125: -123, 250: -120, 500: -117}[bw]
        floor = floor_base + chosen
        snr = tx - coax - floor
        return {"task_id": tid, "status": "valid", "nf_db": chosen, "floor_dbm": floor, "rx_snr_db": snr, "margin_db": snr - dem}

    def fn_check_lorawan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        needed = ("sf", "bw_khz", "payload_bytes", "cr", "header", "region")
        missing = sorted(k for k in needed if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        sf = u.int_in(d["sf"], 7, 12)
        bw = u.int_in(d["bw_khz"], 1, 1000)
        pl = u.int_in(d["payload_bytes"], 0, 255)
        cr = u.int_in(d["cr"], 1, 4)
        ih = u.int_in(d["header"], 0, 1)
        reg = u.str_id(d["region"])
        if None in (sf, bw, pl, cr, ih, reg) or bw not in (125, 250, 500) or reg not in ("EU868", "US915", "AS923"):
            return u.inv(tid, "invalid")
        if reg == "US915" and (sf < 7 or sf > 10):
            return u.inv(tid, "invalid")
        if reg == "US915":
            max_pl = {7: 242, 8: 125, 9: 53, 10: 11}[sf]
        else:
            max_pl = {7: 222, 8: 222, 9: 115, 10: 51, 11: 51, 12: 51}[sf]
        sym = (1 << sf) * 1000 // bw
        de = 1 if (sf >= 11 and bw == 125) else 0
        top = 8 * pl - 4 * sf + 44 - 20 * ih
        bot = 4 * (sf - 2 * de)
        blocks = (top + bot - 1) // bot
        if blocks < 0:
            blocks = 0
        syms = 8 + blocks * (cr + 4)
        us = u.div_he(49 * sym, 4) + syms * sym
        return {
            "task_id": tid,
            "status": "valid",
            "sym_us": sym,
            "toa_us": us,
            "toa_ms": u.div_he(us, 1000),
            "tx_interval_ms": u.div_he(us * 100, 1000),
            "tx_interval_s": u.div_he(us * 100, 1000000),
            "max_payload_bytes": max_pl,
            "fits": pl <= max_pl,
        }

    def fn_check_matter(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        needed = ("endpoint", "device_type", "clusters", "attrs", "feature_map")
        missing = sorted(k for k in needed if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        ep = u.int_in(d["endpoint"], 0, 65535)
        dt = u.str_id(d["device_type"])
        fm = u.int_in(d["feature_map"], 0, 4294967295)
        if ep is None or dt is None or fm is None:
            return u.inv(tid, "invalid")
        rules = {"on_off_light": (0x0006, 0x0003), "temp_sensor": (0x0402, 0x0001), "door_lock": (0x0101, 0x0005)}
        if dt not in rules:
            return u.inv(tid, "invalid")
        need_c, mask = rules[dt]
        sets = []
        for key in ("clusters", "attrs"):
            lst = d[key]
            if not isinstance(lst, list) or len(lst) > 64:
                return u.inv(tid, "invalid")
            cur = set()
            for x in lst:
                if not isinstance(x, str) or len(x) < 3 or len(x) > 10 or x[:2].lower() != "0x":
                    return u.inv(tid, "invalid")
                body = x[2:]
                if len(body) < 1 or len(body) > 8 or any(c not in "0123456789abcdefABCDEF" for c in body):
                    return u.inv(tid, "invalid")
                cur.add(int(body, 16))
            sets.append(cur)
        cset, aset = sets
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

    def fn_check_misra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        needed = ("module", "after_init", "functions")
        missing = sorted(k for k in needed if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        mod = u.str_id(d["module"])
        ai = u.int_in(d["after_init"], 0, 1)
        if mod is None or ai is None:
            return u.inv(tid, "invalid")
        funcs = d["functions"]
        if not isinstance(funcs, list) or len(funcs) > 64:
            return u.inv(tid, "invalid")
        g = {}
        a_sum = 0
        u_sum = 0
        n_sum = 0
        for item in funcs:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid")
            nm = u.str_id(item.get("name"))
            cr = item.get("calls")
            if nm is None or nm in g or not isinstance(cr, list) or len(cr) > 64:
                return u.inv(tid, "invalid")
            edges = set()
            for edge in cr:
                ev = u.str_id(edge)
                if ev is None:
                    return u.inv(tid, "invalid")
                edges.add(ev)
            al = u.int_in(item.get("alloc"), 0, 1000)
            ub = u.int_in(item.get("unbraced"), 0, 10000)
            nv = u.int_in(item.get("nar"), 0, 10000)
            if al is None or ub is None or nv is None:
                return u.inv(tid, "invalid")
            g[nm] = edges
            a_sum += al
            u_sum += ub
            n_sum += nv
        rec = 0
        for nm, edges in g.items():
            visited = set()
            todo = list(edges)
            while todo:
                at = todo.pop()
                if at in visited:
                    continue
                visited.add(at)
                if at in g:
                    todo.extend(g[at])
            if nm in visited:
                rec += 1
        heap = a_sum if ai == 1 else 0
        ok = heap == 0 and rec == 0 and u_sum == 0 and n_sum == 0
        return {
            "task_id": tid,
            "status": "valid",
            "heap_after_init": heap,
            "recursive_fns": rec,
            "unbraced": u_sum,
            "narrowing": n_sum,
            "misra_ok": ok,
        }

    def fn_check_mqtt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        needed = ("topics", "max_payload_kb", "qos", "tls_cipher", "sram_kb")
        missing = sorted(k for k in needed if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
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
        topic_total = 0
        for t in topics:
            if not isinstance(t, str) or not t or len(t) > 128 or not t.isascii():
                return u.inv(tid, "invalid")
            topic_total += len(t) + 17
        payload = mp * 1024
        tx_bytes = payload + 64
        rx_bytes = payload + 64
        qos_bytes = 0
        if qos == 1:
            qos_bytes = payload + 16
        elif qos == 2:
            qos_bytes = 2 * payload + 32
        tls_bytes = tls_map[tls]
        total = topic_total + tx_bytes + rx_bytes + qos_bytes + tls_bytes
        sram = sram_kb * 1024
        return {
            "task_id": tid,
            "status": "valid",
            "topic_bytes": topic_total,
            "tls_bytes": tls_bytes,
            "tx_bytes": tx_bytes,
            "rx_bytes": rx_bytes,
            "qos_bytes": qos_bytes,
            "total_bytes": total,
            "sram_bytes": sram,
            "fits": total <= sram,
        }

    CHECK_FNS = {
        "sw-fw-lora-sx1262-budget-audit": fn_check_lora,
        "sw-fw-lorawan-airtime-duty-calc": fn_check_lorawan,
        "sw-fw-matter-cluster-descriptor": fn_check_matter,
        "sw-fw-misra-c-safety-lint": fn_check_misra,
        "sw-fw-mqtt-iot-ram-budget": fn_check_mqtt,
    }
    return CHECK_FNS


def _init_b1():
    import math

    def fn_check_packed(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("struct_spec", "endian")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        spec = d["struct_spec"]
        endian = d["endian"]
        if not isinstance(spec, str) or len(spec) < 1 or len(spec) > 200:
            return u.inv(tid, "bad_spec")
        if not isinstance(endian, str) or not (endian == "le" or endian == "be"):
            return u.inv(tid, "bad_endian")
        chunks = spec.split(";")
        if len(chunks) > 64 or "" in chunks:
            return u.inv(tid, "bad_spec")
        smap = {"u8": 1, "u16": 2, "u32": 4, "u64": 8}
        pos = 0
        used = 0
        seen = set()
        out = []
        bad = 0
        for ch in chunks:
            f = ch.split(":")
            if len(f) != 2:
                return u.inv(tid, "bad_spec")
            t, nm = f[0], f[1]
            if len(nm) < 1 or len(nm) > 24 or len(seen) > 64:
                return u.inv(tid, "bad_spec")
            for c in nm:
                if not (c.isalnum() or c == "_"):
                    return u.inv(tid, "bad_spec")
            if nm in seen:
                return u.inv(tid, "bad_spec")
            seen.add(nm)
            if t in smap:
                if used != 0:
                    pos += 1
                    used = 0
                sz = smap[t]
                off = pos
                m = sz > 1 and (off % sz) != 0
                bad += 1 if m else 0
                out.append({"name": nm, "offset": off, "size": sz, "bit": -1, "misaligned": m})
                pos += sz
            else:
                if not (len(t) >= 2 and t[0] == "b" and len(t) <= 3 and u.digits(t[1:])):
                    return u.inv(tid, "bad_spec")
                nb = int(t[1:])
                if nb < 1 or nb > 8:
                    return u.inv(tid, "bad_spec")
                off = pos
                b = used
                if b + nb > 8:
                    pos += 1
                    off = pos
                    b = 0
                out.append({"name": nm, "offset": off, "size": 0, "bit": b, "misaligned": False})
                used = b + nb
                if used == 8:
                    pos += 1
                    used = 0
            if pos > 4096:
                return u.inv(tid, "bad_spec")
        total = pos + (1 if used != 0 else 0)
        return {"task_id": tid, "status": "valid", "sizeof": total, "field_count": len(out),
                "unaligned_count": bad, "all_aligned": bad == 0, "endian": endian, "layout": out}

    def fn_check_via(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("n", "drill_um", "plate_um", "thick_um", "p_mw", "r_base_mk", "t_amb_c", "t_max_c")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        vals = []
        lims = [(1, 4096), (50, 10000), (1, 500), (100, 20000), (0, 1000000), (0, 1000000), (-60, 200), (-60, 300)]
        for k, (lo, hi) in zip(req, lims):
            v = u.int_in(d.get(k), lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals.append(v)
        n, drill, plate, thick, p_mw, r_base, t_amb, t_max = vals
        if 2 * plate >= drill:
            return u.inv(tid, "bad_geometry")
        d2 = drill - 2 * plate
        diff = drill * drill - d2 * d2
        top = thick * 452_000_000_000
        bot = 136_675 * diff
        r_via = u.div_he(top, bot)
        r_arr = u.div_he(top, bot * n)
        r_tot = r_base + r_arr
        tj = t_amb + u.div_he(p_mw * r_tot, 1_000_000)
        return {"task_id": tid, "status": "valid", "r_via_mk": r_via, "r_array_mk": r_arr,
                "r_total_mk": r_tot, "tj_c": tj, "margin_c": t_max - tj, "under_limit": tj <= t_max}

    def fn_check_spacing(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("vrms", "pd", "alt_m", "coated")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        a = u.int_in(d.get("vrms"), 1, 1000)
        b = u.int_in(d.get("pd"), 1, 4)
        c = u.int_in(d.get("alt_m"), 0, 5000)
        cov = d.get("coated")
        if a is None or b is None or c is None or type(cov) is not bool:
            return u.inv(tid, "bad_field")
        raw = 100 + 10 * (a - 30 if a > 30 else 0)
        clear = u.div_he(raw * 2, 3) if cov else raw
        pmap = {1: 80, 2: 100, 3: 125, 4: 160}
        amap = 100 if c <= 2000 else (125 if c <= 3000 else 150)
        creep = u.div_he(raw * pmap[b] * amap, 10000)
        return {"task_id": tid, "status": "valid", "clearance_um": clear, "creepage_um": creep,
                "coated": cov, "pd": b, "ok": creep >= clear}

    def fn_check_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("er_x100", "h_um", "w_um", "s_um", "t_um", "target_ohm", "skew_ps")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        er = u.int_in(d.get("er_x100"), 100, 2000)
        h = u.int_in(d.get("h_um"), 20, 5000)
        w = u.int_in(d.get("w_um"), 10, 5000)
        s = u.int_in(d.get("s_um"), 10, 5000)
        t = u.int_in(d.get("t_um"), 1, 200)
        tgt = u.int_in(d.get("target_ohm"), 90, 100)
        sk = u.int_in(d.get("skew_ps"), 0, 1000)
        if er is None or h is None or w is None or s is None or t is None or tgt is None or sk is None:
            return u.inv(tid, "bad_field")
        if tgt != 90 and tgt != 100:
            return u.inv(tid, "bad_field")
        import math as _m
        root = _m.isqrt(er)
        if root < 1:
            return u.inv(tid, "bad_field")
        z0 = u.div_he(3_770_000 * h, root * (w + t))
        cp = u.div_he(s * 100, s + 2 * h)
        fp = 100 - u.div_he(48 * cp, 100)
        zd = u.div_he(2 * z0 * fp, 100)
        tm = tgt * 1000
        tz = u.div_he(tm, 10)
        okz = -tz <= (zd - tm) <= tz
        oks = sk <= 10
        return {"task_id": tid, "status": "valid", "z0_mohm": z0, "zdiff_mohm": zd,
                "target_mohm": tm, "err_mohm": zd - tm,
                "within_impedance": okz, "within_skew": oks, "ok": okz and oks}

    def fn_check_pdm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("osr", "fs_hz", "channels", "half_frames", "fifo_words")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        lo_hi = [(2, 4096), (8000, 192000), (1, 8), (1, 100000), (1, 1000000)]
        got = []
        for k, (lo, hi) in zip(req, lo_hi):
            v = u.int_in(d.get(k), lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            got.append(v)
        osr, fs, ch, hf, fw = got
        clk = fs * osr
        pcm = u.div_he(clk, osr)
        need = ch * hf * 2
        irq = u.div_he(fs * 1000, hf)
        ckok = clk >= 1_000_000 and clk <= 3_250_000
        fok = need <= fw
        return {"task_id": tid, "status": "valid", "pdm_clk_hz": clk, "pcm_hz": pcm,
                "clk_ok": ckok, "fifo_words_needed": need, "fifo_ok": fok,
                "irq_mhz": irq, "ok": ckok and fok and pcm == fs}

    CHECK_FNS = {
        "sw-fw-packed-struct-abi-layout": fn_check_packed,
        "sw-fw-pcb-copper-via-stitch-calc": fn_check_via,
        "sw-fw-pcb-creepage-clearance-calc": fn_check_spacing,
        "sw-fw-pcb-diffpair-impedance-qa": fn_check_diff,
        "sw-fw-pdm-mic-decimation-calc": fn_check_pdm,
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
    return CHECK_FNS


def _init_b2():
    def fn_check_pid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("kp", "ki", "kd", "ts_ms", "out_lim")
        miss = [name for name in req if name not in d]
        if len(miss):
            return u.need(tid, miss)

        def to_q15(x):
            if not isinstance(x, str) or len(x) > 24:
                return None
            t = x
            sign = 1
            if t[:1] == "-":
                sign = -1
                t = t[1:]
            elif t[:1] == "+":
                t = t[1:]
            if not t:
                return None
            bits = t.split(".")
            if len(bits) > 2:
                return None
            whole = bits[0]
            frac_s = bits[1] if len(bits) == 2 else ""
            if not whole or not all("0" <= c <= "9" for c in whole):
                return None
            if len(frac_s) > 6 or (frac_s and not all("0" <= c <= "9" for c in frac_s)):
                return None
            milli = int((frac_s + "000000")[:6])
            val = sign * (int(whole) * 1000000 + milli)
            q = u.div_he(val * 32768, 1000000)
            if q < -32768 or q > 32767:
                return None
            return q

        qp = to_q15(d.get("kp"))
        qi = to_q15(d.get("ki"))
        qd = to_q15(d.get("kd"))
        if qp is None or qi is None or qd is None:
            return u.inv(tid, "bad_gain")
        t_ms = u.int_in(d.get("ts_ms"), 1, 60000)
        limit = u.int_in(d.get("out_lim"), 1, 32767)
        if t_ms is None or limit is None:
            return u.inv(tid, "bad_int")
        emax = u.int_in(d.get("err_max", 32768), 1, 32768)
        if emax is None:
            return u.inv(tid, "bad_int")
        amax = (abs(qp) + abs(qi) + abs(qd)) * emax
        if amax > (1 << 63) - 1:
            return u.inv(tid, "overflow")
        return {"task_id": tid, "status": "valid", "kp_q15": qp, "ki_q15": qi,
                "kd_q15": qd, "ts_ms": t_ms, "accum_max": amax, "fits_int64": True}

    def fn_check_pnp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "fiducials" not in d:
            return u.need(tid, ["fiducials"])
        fid = u.int_in(d.get("fiducials"), 0, 100)
        if fid is None or fid < 3:
            return u.inv(tid, "bad_fiducials")
        parsed_rows = []
        raw_csv = d.get("placements_csv")
        if "placements_csv" in d and raw_csv is not None:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "bad_csv")
            header = ("ref", "rot", "zero", "place")
            out = u.parse_csv(raw_csv, header, max_rows=50)
            if out is None:
                return u.inv(tid, "bad_csv")
            for idx, r in enumerate(out):
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_csv")
                if idx == 0 and tuple(r) == header:
                    continue
                ref = u.str_id(r[0], cap=40)
                rot = u.csv_int(r[1], -3600, 3600)
                zero = u.csv_int(r[2], -3600, 3600)
                place = u.csv_bool(r[3])
                if ref is None or rot is None or zero is None or place is None:
                    return u.inv(tid, "bad_row")
                parsed_rows.append((ref, rot, zero, place))
        elif "placements" in d and d.get("placements") is not None:
            plist = d.get("placements")
            if not isinstance(plist, list):
                return u.inv(tid, "bad_placements")
            for item in plist:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                ref = u.str_id(item.get("ref"), cap=40)
                rot = u.int_in(item.get("rot"), -3600, 3600)
                zero = u.int_in(item.get("zero", 0), -3600, 3600)
                place = item.get("place", True)
                if ref is None or rot is None or zero is None or not isinstance(place, bool):
                    return u.inv(tid, "bad_row")
                parsed_rows.append((ref, rot, zero, place))
        else:
            return u.need(tid, ["placements_csv"])
        refs = set()
        total_rot = 0
        placed_n = 0
        for ref, rot, zero, place in parsed_rows:
            if ref in refs:
                return u.inv(tid, "bad_duplicates")
            refs.add(ref)
            total_rot += (rot - zero) % 360
            if place:
                placed_n += 1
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
            if bset != refs:
                return u.inv(tid, "bad_bom")
        return {"task_id": tid, "status": "valid", "count": len(parsed_rows),
                "placed": placed_n, "fiducials": fid, "rot_sum": total_rot}

    def fn_check_rail(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "rails" not in d:
            return u.need(tid, ["rails"])
        rails = d.get("rails")
        if not isinstance(rails, list) or len(rails) == 0 or len(rails) > 64:
            return u.inv(tid, "bad_rails")
        meta = {}
        for entry in rails:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_rails")
            rid = u.str_id(entry.get("id"), cap=40)
            if rid is None or rid in meta:
                return u.inv(tid, "bad_id")
            parent = entry.get("after", "")
            if parent is None:
                parent = ""
            if not isinstance(parent, str) or len(parent) > 40:
                return u.inv(tid, "bad_after")
            delay = u.int_in(entry.get("delay_ms"), 0, 1000000)
            if delay is None:
                return u.inv(tid, "bad_delay")
            back = entry.get("backdrive", False)
            if not isinstance(back, bool):
                return u.inv(tid, "bad_flag")
            if back:
                return u.inv(tid, "backdrive")
            meta[rid] = (parent, delay)
        times = {}
        mark = {}
        for rid in meta:
            if mark.get(rid, 0) == 2:
                continue
            stack = []
            cur = rid
            while cur:
                m = mark.get(cur, 0)
                if m == 1:
                    return u.inv(tid, "cycle")
                if m == 2:
                    break
                mark[cur] = 1
                stack.append(cur)
                up = meta[cur][0]
                if up and up not in meta:
                    return u.inv(tid, "missing_parent")
                cur = up
            while stack:
                node = stack.pop()
                up, delay = meta[node]
                times[node] = (times[up] if up else 0) + delay
                mark[node] = 2
        return {"task_id": tid, "status": "valid", "rail_count": len(meta),
                "max_start_ms": max(times.values()) if times else 0, "acyclic": True}

    def fn_check_rb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("capacity", "atomic_head", "atomic_tail", "mask_index")
        miss = [name for name in req if name not in d]
        if miss:
            return u.need(tid, miss)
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

    def fn_check_pio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "programs" not in d:
            return u.need(tid, ["programs"])
        progs = d.get("programs")
        if not isinstance(progs, list) or len(progs) == 0 or len(progs) > 4:
            return u.inv(tid, "bad_programs")
        total = 0
        used = 0
        for prog in progs:
            if not isinstance(prog, dict):
                return u.inv(tid, "bad_program")
            n = u.int_in(prog.get("instr"), 1, 32)
            pm = u.int_in(prog.get("pin_mask"), 0, (1 << 30) - 1)
            if n is None or pm is None:
                return u.inv(tid, "bad_program")
            jumps = prog.get("jumps", [])
            if not isinstance(jumps, list) or len(jumps) > 32:
                return u.inv(tid, "bad_jump")
            for target in jumps:
                if u.int_in(target, 0, n - 1) is None:
                    return u.inv(tid, "bad_jump")
            total += n
            if total > 32:
                return u.inv(tid, "instr_budget")
            if used & pm:
                return u.inv(tid, "pin_conflict")
            used |= pm
        return {"task_id": tid, "status": "valid", "total_instr": total,
                "sm_count": len(progs), "pins_used": bin(used).count("1")}

    CHECK_FNS = {
        "sw-fw-pid-q15-fixedpoint-check": fn_check_pid,
        "sw-fw-pnp-centroid-rotation-check": fn_check_pnp,
        "sw-fw-power-rail-sequence-dag": fn_check_rail,
        "sw-fw-ringbuffer-pow2-audit": fn_check_rb,
        "sw-fw-rp2040-pio-instr-budget": fn_check_pio,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_spi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("capacity_bytes", "addr4b", "qe_bit", "page_size")
        absent = [k for k in keys if k not in d]
        if absent:
            return u.need(tid, absent)
        cap = u.int_in(d.get("capacity_bytes"), 256, 1099511627776)
        qe = u.int_in(d.get("qe_bit"), 0, 7)
        page = u.int_in(d.get("page_size"), 1, 65536)
        addr4b = d.get("addr4b")
        if cap is None or qe is None or page is None or type(addr4b) is not bool:
            return u.inv(tid, "bad_value")
        capacity_pow2 = cap > 0 and (cap & (cap - 1)) == 0
        over_16mb = cap > 16777216
        addr4b_ok = (not over_16mb) or addr4b
        page_256_ok = page == 256
        qe_bit_ok = qe == 1
        capacity_mib = u.div_he(cap, 1048576)
        ok = capacity_pow2 and addr4b_ok and page_256_ok and qe_bit_ok
        return {"task_id": tid, "status": "valid", "capacity_pow2": capacity_pow2,
                "over_16mb": over_16mb, "addr4b_ok": addr4b_ok, "page_256_ok": page_256_ok,
                "qe_bit_ok": qe_bit_ok, "capacity_mib": capacity_mib, "ok": ok}

    def fn_check_stack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("stack_limit", "main_frames", "isr_frames")
        absent = [k for k in keys if k not in d]
        if absent:
            return u.need(tid, absent)
        limit = u.int_in(d.get("stack_limit"), 16, 1000000000)
        main = d.get("main_frames")
        isr = d.get("isr_frames")
        if limit is None or not isinstance(main, list) or not isinstance(isr, list):
            return u.inv(tid, "bad_value")
        if not (1 <= len(main) <= 64) or len(isr) > 32:
            return u.inv(tid, "bad_value")
        main_bytes = 0
        for v in main:
            n = u.int_in(v, 0, 100000)
            if n is None:
                return u.inv(tid, "bad_value")
            main_bytes += n
        isr_bytes = 0
        for v in isr:
            n = u.int_in(v, 0, 100000)
            if n is None:
                return u.inv(tid, "bad_value")
            isr_bytes += n
        worst = main_bytes + isr_bytes
        within = worst < limit
        margin = limit - worst
        return {"task_id": tid, "status": "valid", "main_bytes": main_bytes, "isr_bytes": isr_bytes,
                "worst_case_bytes": worst, "margin_bytes": margin, "within_limit": within, "ok": within}

    def fn_check_motor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("rsense_mohm", "motor_rms_ma", "driver_cap_ma")
        absent = [k for k in keys if k not in d]
        if absent:
            return u.need(tid, absent)
        rsense = u.int_in(d.get("rsense_mohm"), 1, 10000)
        rms = u.int_in(d.get("motor_rms_ma"), 1, 200000)
        cap = u.int_in(d.get("driver_cap_ma"), 1, 200000)
        if rsense is None or rms is None or cap is None:
            return u.inv(tid, "bad_value")
        peak = u.div_he(rms * 1414, 1000)
        vref_uv = peak * (8 * rsense)
        vref_mv = u.div_he(vref_uv, 1000)
        within = peak <= cap
        eff = peak if within else cap
        power_nw = (rms * rms) * rsense
        power_mw = u.div_he(power_nw, 1000000)
        return {"task_id": tid, "status": "valid", "peak_ma": peak, "vref_uv": vref_uv,
                "vref_mv": vref_mv, "within_cap": within, "effective_peak_ma": eff,
                "rsense_power_nw": power_nw, "rsense_power_mw": power_mw, "ok": within}

    def fn_check_swd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("nets", "swdio_pull", "swclk_pull", "nreset_pull")
        absent = [k for k in keys if k not in d]
        if absent:
            return u.need(tid, absent)
        nets_raw = d.get("nets")
        sp = d.get("swdio_pull")
        cp = d.get("swclk_pull")
        rp = d.get("nreset_pull")
        if type(nets_raw) is not str or len(nets_raw) == 0 or len(nets_raw) > 200:
            return u.inv(tid, "bad_value")
        if type(sp) is not str or type(cp) is not str or type(rp) is not str:
            return u.inv(tid, "bad_value")
        allowed = ("up", "down", "none")
        if sp not in allowed or cp not in allowed or rp not in allowed:
            return u.inv(tid, "bad_value")
        nets = [x.strip() for x in nets_raw.split(",")]
        if len(nets) != 10:
            return u.inv(tid, "bad_value")
        exp = ("VTref", "SWDIO", "GND", "SWCLK", "GND", "SWO", "KEY", "NC", "GNDDetect", "nRESET")
        mismatches = sum(1 for i in range(10) if nets[i] != exp[i])
        bijection_ok = mismatches == 0
        vtref_ok = nets[0] == "VTref"
        swdio_ok = nets[1] == "SWDIO"
        swclk_ok = nets[3] == "SWCLK"
        gnd_ok = nets[2] == "GND" and nets[4] == "GND"
        nreset_ok = nets[9] == "nRESET"
        straps_ok = sp == "up" and cp == "down" and rp == "up"
        ok = bijection_ok and straps_ok
        return {"task_id": tid, "status": "valid", "bijection_ok": bijection_ok,
                "mismatch_count": mismatches, "vtref_ok": vtref_ok, "swdio_ok": swdio_ok,
                "swclk_ok": swclk_ok, "gnd_ok": gnd_ok, "nreset_ok": nreset_ok,
                "straps_ok": straps_ok, "ok": ok}

    def fn_check_uart(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("baud", "bits_per_byte", "task_latency_ms", "irq_disable_us", "burst_bytes")
        absent = [k for k in keys if k not in d]
        if absent:
            return u.need(tid, absent)
        baud = u.int_in(d.get("baud"), 300, 20000000)
        bpb = u.int_in(d.get("bits_per_byte"), 5, 12)
        lat = u.int_in(d.get("task_latency_ms"), 0, 100000)
        irq = u.int_in(d.get("irq_disable_us"), 0, 10000000)
        burst = u.int_in(d.get("burst_bytes"), 0, 1000000)
        if baud is None or bpb is None or lat is None or irq is None or burst is None:
            return u.inv(tid, "bad_value")
        total_us = lat * 1000 + irq
        denom = bpb * 1000000
        wire_bytes = -((-baud * total_us) // denom)
        worst = wire_bytes + burst
        ring = 1 if worst <= 1 else 1 << ((worst - 1).bit_length())
        ring_pow2 = ring > 0 and (ring & (ring - 1)) == 0
        return {"task_id": tid, "status": "valid", "total_window_us": total_us, "wire_bytes": wire_bytes,
                "worst_bytes": worst, "required_ring_bytes": ring, "ring_is_pow2": ring_pow2,
                "ok": ring >= worst}

    CHECK_FNS = {
        "sw-fw-spi-flash-jedec-sfdp-lint": fn_check_spi,
        "sw-fw-static-stack-depth-calc": fn_check_stack,
        "sw-fw-step-motor-current-vref": fn_check_motor,
        "sw-fw-swd-jtag-header-pinout-qa": fn_check_swd,
        "sw-fw-uart-ring-dma-overflow-calc": fn_check_uart,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
