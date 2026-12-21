#!/usr/bin/env python3
"""Deterministic renderer for ble-gatt-profile-lint."""
from __future__ import annotations

def _hex_to_bytes(s: str) -> bytes:
    cleaned = "".join(s.split())
    if len(cleaned) % 2 != 0:
        raise ValueError("odd hex length")
    return bytes(int(cleaned[i:i + 2], 16) for i in range(0, len(cleaned), 2))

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
  "ble-gatt-profile-lint": "ble-gatt-profile-lint",
  "can-dbc-bitpack-audit": "can-dbc-bitpack-audit",
  "i2c-bus-address-audit": "i2c-bus-address-audit",
  "iot-battery-life-budget": "iot-battery-life-budget",
  "linker-flash-ram-budget": "linker-flash-ram-budget",
  "mcu-pinmux-conflict-check": "mcu-pinmux-conflict-check",
  "modbus-register-map-lint": "modbus-register-map-lint",
  "pcb-trace-width-ipc2221": "pcb-trace-width-ipc2221",
  "pwm-timer-prescaler-calc": "pwm-timer-prescaler-calc",
  "stepper-steps-per-mm": "stepper-steps-per-mm",
  "sw-fw-adc-antialias-rc-calc": "sw-fw-adc-antialias-rc-calc",
  "sw-fw-at-modem-parser-vectors": "sw-fw-at-modem-parser-vectors",
  "sw-fw-bacnet-dnp3-point-lint": "sw-fw-bacnet-dnp3-point-lint",
  "sw-fw-ble-adv-interval-power-calc": "sw-fw-ble-adv-interval-power-calc",
  "sw-fw-bms-cell-cutoff-lut": "sw-fw-bms-cell-cutoff-lut",
  "sw-fw-bom-consolidation-attrition": "sw-fw-bom-consolidation-attrition",
  "sw-fw-boot-fault-injection-vecs": "sw-fw-boot-fault-injection-vecs",
  "sw-fw-brownout-flash-voltage-qa": "sw-fw-brownout-flash-voltage-qa",
  "sw-fw-buck-inductor-ripple-calc": "sw-fw-buck-inductor-ripple-calc",
  "sw-fw-c-bitfield-portability-lint": "sw-fw-c-bitfield-portability-lint"
}
REQ_FIELDS = {
  "ble-gatt-profile-lint": [
    "uuid",
    "char_handles",
    "char_props"
  ],
  "can-dbc-bitpack-audit": [
    "msg_id",
    "dlc",
    "signals"
  ],
  "i2c-bus-address-audit": [
    "sensors",
    "bus_uv",
    "r_total_ohm",
    "bus_farad"
  ],
  "iot-battery-life-budget": [
    "sleep_ua",
    "active_ma_x1000",
    "duty_permille",
    "battery_mah"
  ],
  "linker-flash-ram-budget": [
    "text_bytes",
    "rodata_bytes",
    "data_bytes",
    "bss_bytes",
    "flash_bytes",
    "ram_bytes"
  ],
  "mcu-pinmux-conflict-check": [
    "mcu",
    "assignments"
  ],
  "modbus-register-map-lint": [
    "unit"
  ],
  "pcb-trace-width-ipc2221": [
    "current_ma",
    "temp_rise_c",
    "copper_half_oz",
    "layer"
  ],
  "pwm-timer-prescaler-calc": [
    "clock_hz",
    "target_hz",
    "timer_bits",
    "resolution_bits"
  ],
  "stepper-steps-per-mm": [
    "full_steps_per_rev",
    "microsteps",
    "transmission",
    "pulley_teeth",
    "lead_mm",
    "max_feed_mm_min"
  ],
  "sw-fw-adc-antialias-rc-calc": [
    "sensor_bw_hz",
    "adc_rate_hz",
    "r_ohm",
    "c_pf",
    "bits",
    "acq_ns",
    "dma_block_samples"
  ],
  "sw-fw-at-modem-parser-vectors": [
    "cmd",
    "urc_count",
    "payload_len",
    "crlf_split_at",
    "max_line"
  ],
  "sw-fw-bacnet-dnp3-point-lint": [
    "points"
  ],
  "sw-fw-ble-adv-interval-power-calc": [
    "adv_interval_ms",
    "tx_dbm",
    "payload_bytes",
    "tx_current_ma",
    "tx_time_us",
    "sleep_ua",
    "scan_interval_ms"
  ],
  "sw-fw-bms-cell-cutoff-lut": [
    "chemistry",
    "series_count",
    "cell_ov_mv",
    "cell_uv_mv",
    "balance_delta_mv",
    "shunt_mohm",
    "adc_lsb_uv",
    "jeita_temp_c"
  ],
  "sw-fw-bom-consolidation-attrition": [
    "bom_csv",
    "build_qty",
    "attrition_pct"
  ],
  "sw-fw-boot-fault-injection-vecs": [
    "image_hex",
    "magic_hex",
    "version",
    "min_version"
  ],
  "sw-fw-brownout-flash-voltage-qa": [
    "bor_falling_mv",
    "bor_tol_mv",
    "vprog_min_mv",
    "ripple_mv"
  ],
  "sw-fw-buck-inductor-ripple-calc": [
    "vin_mv",
    "vout_mv",
    "iload_ma",
    "fsw_khz",
    "l_uh",
    "isat_ma"
  ],
  "sw-fw-c-bitfield-portability-lint": [
    "source"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ble-gatt-profile-lint": [
    "char_handles",
    "char_props",
    "uuid"
  ],
  "can-dbc-bitpack-audit": [
    "dlc",
    "msg_id",
    "signals"
  ],
  "i2c-bus-address-audit": [
    "bus_farad",
    "bus_uv",
    "r_total_ohm",
    "sensors"
  ],
  "iot-battery-life-budget": [
    "active_ma_x1000",
    "battery_mah",
    "duty_permille",
    "sleep_ua"
  ],
  "linker-flash-ram-budget": [
    "bss_bytes",
    "data_bytes",
    "flash_bytes",
    "ram_bytes",
    "rodata_bytes",
    "text_bytes"
  ],
  "mcu-pinmux-conflict-check": [
    "assignments",
    "mcu"
  ],
  "modbus-register-map-lint": [
    "register_csv",
    "registers",
    "unit"
  ],
  "pcb-trace-width-ipc2221": [
    "copper_half_oz",
    "current_ma",
    "layer",
    "temp_rise_c"
  ],
  "pwm-timer-prescaler-calc": [
    "clock_hz",
    "resolution_bits",
    "target_hz",
    "timer_bits"
  ],
  "stepper-steps-per-mm": [
    "full_steps_per_rev",
    "lead_mm",
    "max_feed_mm_min",
    "microsteps",
    "pulley_teeth",
    "transmission"
  ],
  "sw-fw-adc-antialias-rc-calc": [
    "acq_ns",
    "adc_rate_hz",
    "bits",
    "c_pf",
    "dma_block_samples",
    "r_ohm",
    "sensor_bw_hz"
  ],
  "sw-fw-at-modem-parser-vectors": [
    "cmd",
    "crlf_split_at",
    "max_line",
    "payload_len",
    "urc_count"
  ],
  "sw-fw-bacnet-dnp3-point-lint": [
    "points",
    "points_csv"
  ],
  "sw-fw-ble-adv-interval-power-calc": [
    "adv_interval_ms",
    "payload_bytes",
    "scan_interval_ms",
    "sleep_ua",
    "tx_current_ma",
    "tx_dbm",
    "tx_time_us"
  ],
  "sw-fw-bms-cell-cutoff-lut": [
    "adc_lsb_uv",
    "balance_delta_mv",
    "cell_ov_mv",
    "cell_uv_mv",
    "chemistry",
    "jeita_temp_c",
    "series_count",
    "shunt_mohm"
  ],
  "sw-fw-bom-consolidation-attrition": [
    "attrition_pct",
    "bom",
    "bom_csv",
    "build_qty"
  ],
  "sw-fw-boot-fault-injection-vecs": [
    "image_hex",
    "magic_hex",
    "min_version",
    "version"
  ],
  "sw-fw-brownout-flash-voltage-qa": [
    "bor_falling_mv",
    "bor_tol_mv",
    "ripple_mv",
    "vprog_min_mv"
  ],
  "sw-fw-buck-inductor-ripple-calc": [
    "fsw_khz",
    "iload_ma",
    "isat_ma",
    "l_uh",
    "vin_mv",
    "vout_mv"
  ],
  "sw-fw-c-bitfield-portability-lint": [
    "source",
    "wire_protocol"
  ]
}.items()}
CSV_MODES = {
  "modbus-register-map-lint": [
    "registers",
    "register_csv"
  ],
  "sw-fw-bacnet-dnp3-point-lint": [
    "points",
    "points_csv"
  ],
  "sw-fw-bom-consolidation-attrition": [
    "bom",
    "bom_csv"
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
    import re

    UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$")

    def fn_render_gatt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "unknown_field")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        uuid = u.str_id(d.get("uuid"), 40)
        if uuid is None or not UUID_RE.match(uuid):
            return u.inv(tid, "bad_uuid")
        handles = d.get("char_handles")
        props = d.get("char_props")
        if not isinstance(handles, list) or not isinstance(props, list):
            return u.inv(tid, "bad_lists")
        if len(handles) == 0 or len(handles) > 16 or len(handles) != len(props):
            return u.inv(tid, "bad_length")
        seen = set()
        handles_out = []
        for h in handles:
            if isinstance(h, bool) or not isinstance(h, int) or h < 1 or h > 0xFFFF:
                return u.inv(tid, "bad_handle")
            if h in seen:
                return u.inv(tid, "duplicate_handle")
            seen.add(h)
            handles_out.append(h)
        props_out = []
        for p in props:
            if isinstance(p, bool) or not isinstance(p, int) or p < 0 or p > 7:
                return u.inv(tid, "bad_props")
            if p & 0x07 == 0:
                return u.inv(tid, "no_props")
            if p & 0x05 == 0x05:
                return u.inv(tid, "bad_prop_combo")
            props_out.append(p)
        return {"task_id": tid, "status": "valid", "uuid": uuid.lower(), "count": len(handles_out),
                "handles": sorted(handles_out), "props": props_out, "mtu_ok": True}

    def fn_render_can(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "unknown_field")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        msg_id = u.int_in(d.get("msg_id"), 0, 0x1FFFFFFF)
        dlc = u.int_in(d.get("dlc"), 0, 8)
        if msg_id is None:
            return u.inv(tid, "bad_msg_id")
        if dlc is None:
            return u.inv(tid, "bad_dlc")
        sigs = d.get("signals")
        if not isinstance(sigs, list) or len(sigs) == 0 or len(sigs) > 64:
            return u.inv(tid, "bad_signals")
        used = 0
        names = set()
        for s in sigs:
            if not isinstance(s, dict) or set(s.keys()) != {"name", "start", "length", "motorola"}:
                return u.inv(tid, "bad_signal")
            nm = u.str_id(s.get("name"), 32)
            if nm is None or nm in names:
                return u.inv(tid, "bad_signal_name")
            names.add(nm)
            st = u.int_in(s.get("start"), 0, 63)
            ln = u.int_in(s.get("length"), 1, 64)
            mo = s.get("motorola")
            if st is None or ln is None or type(mo) is not bool:
                return u.inv(tid, "bad_signal")
            if st + ln > dlc * 8:
                return u.inv(tid, "out_of_bounds")
            mask = ((1 << ln) - 1) << st
            if used & mask:
                return u.inv(tid, "overlap")
            used |= mask
        return {"task_id": tid, "status": "valid", "msg_id": msg_id, "dlc": dlc,
                "bitmap_hex": format(used, "016x"), "bits_used": bin(used).count("1"),
                "signal_count": len(sigs), "free_bits": dlc * 8 - bin(used).count("1")}

    def fn_render_i2c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "unknown_field")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        sensors = d.get("sensors")
        if not isinstance(sensors, list) or len(sensors) == 0 or len(sensors) > 32:
            return u.inv(tid, "bad_sensors")
        used = set()
        addrs = []
        for s in sensors:
            if not isinstance(s, dict) or set(s.keys()) != {"name", "addr"}:
                return u.inv(tid, "bad_sensor")
            nm = u.str_id(s.get("name"), 32)
            ad = u.int_in(s.get("addr"), 0x08, 0x77)
            if nm is None:
                return u.inv(tid, "bad_sensor_name")
            if ad is None:
                return u.inv(tid, "bad_addr")
            if ad in used:
                return u.inv(tid, "collision")
            used.add(ad)
            addrs.append(ad)
        bus_uv = u.int_in(d.get("bus_uv"), 1000000, 5500000)
        r_total = u.int_in(d.get("r_total_ohm"), 100, 100000)
        c_farad = u.int_in(d.get("bus_farad"), 1, 1000000000)
        if bus_uv is None or r_total is None or c_farad is None:
            return u.inv(tid, "bad_elec")
        # rise time ns = 0.8473 * R * C (bus_farad in pF) -> ns; rc_us in us
        t_ns = u.div_he(8473 * r_total * c_farad, 10000000)
        rc = u.div_he(r_total * c_farad, 1000000)
        return {"task_id": tid, "status": "valid", "addrs": sorted(addrs), "count": len(addrs),
                "r_min_ohm": u.div_he(bus_uv, 3000), "r_max_ohm": u.div_he(bus_uv, 300),
                "rise_ns": t_ns, "rc_us": rc}

    def fn_render_batt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "unknown_field")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        sleep_ua = u.int_in(d.get("sleep_ua"), 0, 10000000)
        active_ua = u.int_in(d.get("active_ma_x1000"), 0, 1000000000)
        duty = u.int_in(d.get("duty_permille"), 1, 999)
        mah = u.int_in(d.get("battery_mah"), 1, 1000000)
        if sleep_ua is None or active_ua is None or duty is None or mah is None:
            return u.inv(tid, "bad_nums")
        avg_ua = u.div_he(sleep_ua * (1000 - duty) + active_ua * duty, 1000)
        if avg_ua <= 0:
            return u.inv(tid, "bad_nums")
        usable_uah = u.div_he(mah * 1000 * 85, 100)
        hours = u.div_he(usable_uah, avg_ua)
        days = u.div_he(hours, 24)
        years = u.div_he(days, 365)
        return {"task_id": tid, "status": "valid", "avg_ua": avg_ua, "usable_mah": u.div_he(mah * 85, 100),
                "hours": hours, "days": days, "years": years}

    def fn_render_linker(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "unknown_field")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in ("text_bytes", "rodata_bytes", "data_bytes", "bss_bytes"):
            v = u.int_in(d.get(k), 0, 100000000)
            if v is None:
                return u.inv(tid, "bad_section")
            vals[k] = v
        fb = u.int_in(d.get("flash_bytes"), 1024, 1000000000)
        rb = u.int_in(d.get("ram_bytes"), 1024, 1000000000)
        if fb is None or rb is None:
            return u.inv(tid, "bad_caps")
        flash = vals["text_bytes"] + vals["rodata_bytes"] + vals["data_bytes"]
        ram = vals["data_bytes"] + vals["bss_bytes"]
        if flash > fb:
            return u.inv(tid, "flash_overflow")
        if ram > rb:
            return u.inv(tid, "ram_overflow")
        return {"task_id": tid, "status": "valid", "flash_used": flash, "ram_used": ram,
                "flash_pct": u.div_he(flash * 10000, fb), "ram_pct": u.div_he(ram * 10000, rb),
                "flash_free": fb - flash, "ram_free": rb - ram}

    RENDER_FNS = {
        "ble-gatt-profile-lint": fn_render_gatt,
        "can-dbc-bitpack-audit": fn_render_can,
        "i2c-bus-address-audit": fn_render_i2c,
        "iot-battery-life-budget": fn_render_batt,
        "linker-flash-ram-budget": fn_render_linker,
    }
    return RENDER_FNS


def _init_b1():
    def fn_pinmux_render(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [k for k in ("mcu", "assignments") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ("mcu", "assignments") for k in d.keys()):
            return u.inv(tid, "UNKNOWN_FIELD")
        mcu = u.str_id(d["mcu"])
        if mcu not in ("stm32", "esp32", "rp2040"):
            return u.inv(tid, "BAD_MCU")
        arr = d["assignments"]
        if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 64:
            return u.inv(tid, "BAD_ASSIGNMENTS")
        seen = set()
        out = []
        for item in arr:
            if not isinstance(item, dict):
                return u.inv(tid, "BAD_ASSIGNMENT")
            if any(k not in item for k in ("pin", "signal", "af")):
                return u.inv(tid, "BAD_ASSIGNMENT")
            pin = u.str_id(item["pin"])
            sig = u.str_id(item["signal"])
            af = u.int_in(item["af"], 0, 15)
            if pin is None or sig is None or af is None:
                return u.inv(tid, "BAD_ASSIGNMENT")
            ok_pin = False
            if mcu == "stm32" and len(pin) >= 3 and pin[0] == "P" and pin[1] in "ABCDEFG" and u.digits(pin[2:]):
                ok_pin = 0 <= int(pin[2:]) <= 15
            elif mcu == "esp32" and pin.startswith("GPIO") and u.digits(pin[4:]):
                ok_pin = 0 <= int(pin[4:]) <= 39
            elif mcu == "rp2040" and pin.startswith("GP") and u.digits(pin[2:]):
                ok_pin = 0 <= int(pin[2:]) <= 29
            if not ok_pin:
                return u.inv(tid, "BAD_PIN")
            if not sig.startswith(("SPI", "I2C", "UART", "PWM", "ADC")):
                return u.inv(tid, "BAD_SIGNAL")
            if pin in seen:
                return u.inv(tid, "PIN_CONFLICT")
            seen.add(pin)
            out.append({"pin": pin, "signal": sig, "af": af})
        return {"task_id": tid, "status": "valid", "mcu": mcu, "assignments": out, "pin_count": len(out)}

    def fn_modbus_render(tid, d, u):
        def crc16(data):
            crc = 0xFFFF
            for b in data:
                crc ^= b
                for _ in range(8):
                    if crc & 1:
                        crc = (crc >> 1) ^ 0xA001
                    else:
                        crc >>= 1
            return crc & 0xFFFF

        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "unit" not in d or d["unit"] is None:
            return u.need(tid, ["unit"])
        if any(k not in ("unit", "registers", "register_csv") for k in d.keys()):
            return u.inv(tid, "UNKNOWN_FIELD")
        unit = u.int_in(d["unit"], 0, 255)
        if unit is None:
            return u.inv(tid, "BAD_UNIT")
        regs = []
        if "register_csv" in d and d["register_csv"] is not None:
            raw = d["register_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            rows = u.parse_csv(raw, ("addr", "type", "count", "scale", "ro"), max_rows=50)
            if rows is None or len(rows) < 1:
                return u.inv(tid, "BAD_CSV")
            for r in rows:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "BAD_CSV_ROW")
                addr = u.csv_int(r[0], 0, 65535)
                t = r[1].strip() if isinstance(r[1], str) else None
                if t not in ("u16", "s16", "u32", "s32"):
                    return u.inv(tid, "BAD_TYPE")
                cnt = u.csv_int(r[2], 1, 16)
                scl = u.csv_int(r[3], 1, 10000)
                ro = u.csv_bool(r[4])
                if addr is None or cnt is None or scl is None or ro is None:
                    return u.inv(tid, "BAD_CSV_ROW")
                regs.append({"addr": addr, "type": t, "count": cnt, "scale": scl, "ro": ro})
        elif "registers" in d and d["registers"] is not None:
            raw = d["registers"]
            if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "BAD_REGISTERS")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "BAD_REGISTER")
                if any(k not in item for k in ("addr", "type", "count", "scale", "ro")):
                    return u.inv(tid, "BAD_REGISTER")
                addr = u.int_in(item["addr"], 0, 65535)
                t = item["type"]
                if not isinstance(t, str) or t not in ("u16", "s16", "u32", "s32"):
                    return u.inv(tid, "BAD_TYPE")
                cnt = u.int_in(item["count"], 1, 16)
                scl = u.int_in(item["scale"], 1, 10000)
                ro = item["ro"]
                if addr is None or cnt is None or scl is None or not isinstance(ro, bool):
                    return u.inv(tid, "BAD_REGISTER")
                regs.append({"addr": addr, "type": t, "count": cnt, "scale": scl, "ro": ro})
        else:
            return u.need(tid, ["registers"])
        spans = []
        total = 0
        for r in regs:
            per = 1 if r["type"] in ("u16", "s16") else 2
            span = per * r["count"]
            end = r["addr"] + span
            if end > 65536:
                return u.inv(tid, "ADDR_RANGE")
            total += span
            spans.append((r["addr"], end))
        spans.sort()
        prev = -1
        for s0, e0 in spans:
            if s0 < prev:
                return u.inv(tid, "ADDR_OVERLAP")
            if e0 > prev:
                prev = e0
        sregs = sorted(regs, key=lambda x: (x["addr"], x["type"], x["count"], x["scale"], x["ro"]))
        frames = []
        for frame in ([0x01, 0x03, 0x00, 0x00, 0x00, 0x01], [0x01, 0x06, 0x00, 0x01, 0x00, 0x03]):
            hx = "".join(format(b, "02X") for b in frame)
            c = crc16(frame)
            frames.append(hx + ":" + format(c & 0xFF, "02X") + format((c >> 8) & 0xFF, "02X"))
        return {"task_id": tid, "status": "valid", "unit": unit, "register_count": len(sregs), "total_regs": total, "registers": sregs, "crc16_test": frames}

    def fn_ipc2221_render(tid, d, u):
        def iroot(n, k):
            if n < 2:
                return n
            x = 1 << ((n.bit_length() + k - 1) // k)
            while True:
                y = ((k - 1) * x + n // (x ** (k - 1))) // k
                if y >= x:
                    return x
                x = y

        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("current_ma", "temp_rise_c", "copper_half_oz", "layer")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d.keys()):
            return u.inv(tid, "UNKNOWN_FIELD")
        cur = u.int_in(d["current_ma"], 1, 200000)
        tr = u.int_in(d["temp_rise_c"], 1, 1000)
        hz = u.int_in(d["copper_half_oz"], 1, 16)
        layer = u.str_id(d["layer"])
        if cur is None or tr is None or hz is None or layer not in ("external", "internal"):
            return u.inv(tid, "BAD_FIELD")
        S = 1000000
        k_scl = (48000 if layer == "external" else 24000)
        dt_scl = iroot((tr ** 11) * (S ** 25), 25)
        q_scl = (cur * (S ** 2) * 1000) // (k_scl * dt_scl)
        area_scl = iroot((q_scl ** 40) // (S ** 11), 29)
        thick_scl = (689 * hz * S) // 1000
        width_scl = (area_scl * S) // thick_scl
        wm = u.div_he(width_scl, 1000)
        wmm = u.div_he(width_scl * 25400, S)
        am = u.div_he(area_scl, 1000)
        return {"task_id": tid, "status": "valid", "layer": layer, "area_mil2_milli": am, "width_mil_milli": wm, "width_mm_micro": wmm}

    def fn_pwm_render(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("clock_hz", "target_hz", "timer_bits", "resolution_bits")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d.keys()):
            return u.inv(tid, "UNKNOWN_FIELD")
        clk = u.int_in(d["clock_hz"], 1000, 500000000)
        tgt = u.int_in(d["target_hz"], 1, 100000000)
        bits = u.int_in(d["timer_bits"], 8, 32)
        res = u.int_in(d["resolution_bits"], 1, 32)
        if clk is None or tgt is None or bits is None or res is None:
            return u.inv(tid, "BAD_FIELD")
        if bits not in (16, 32) or res > bits or tgt > clk:
            return u.inv(tid, "BAD_FIELD")
        max_ap = 1 << bits
        min_ap = 1 << res
        max_n = min(65536, clk // (tgt * min_ap) + 2)
        if max_n < 1:
            return u.inv(tid, "NO_SOLUTION")
        best = None
        best_diff = 0
        best_d = 0
        best_n = 0
        best_ap = 0
        for n in range(1, max_n + 1):
            q = clk // (tgt * n)
            for raw_ap in (min_ap, max_ap, q - 1, q, q + 1):
                ap = raw_ap
                if ap < min_ap:
                    ap = min_ap
                elif ap > max_ap:
                    ap = max_ap
                dd = n * ap
                diff = abs(clk - tgt * dd)
                if best is None or diff * best_d < best_diff * dd or (diff * best_d == best_diff * dd and (dd < best_d or (dd == best_d and n < best_n))):
                    best = (n, ap, dd)
                    best_diff = diff
                    best_d = dd
                    best_n = n
                    best_ap = ap
        if best is None:
            return u.inv(tid, "NO_SOLUTION")
        return {"task_id": tid, "status": "valid", "psc": best_n - 1, "arr": best_ap - 1, "timer_bits": bits, "resolution_bits": res, "total_div": best_d, "actual_hz_milli": u.div_he(clk * 1000, best_d), "error_ppm": u.div_he(best_diff * 1000000, tgt * best_d)}

    def fn_stepper_render(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("full_steps_per_rev", "microsteps", "transmission", "pulley_teeth", "lead_mm", "max_feed_mm_min")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d.keys()):
            return u.inv(tid, "UNKNOWN_FIELD")
        full = u.int_in(d["full_steps_per_rev"], 1, 2000)
        mic = u.int_in(d["microsteps"], 1, 256)
        tr = u.str_id(d["transmission"])
        teeth = u.int_in(d["pulley_teeth"], 0, 500)
        lead = u.int_in(d["lead_mm"], 0, 100)
        feed = u.int_in(d["max_feed_mm_min"], 1, 100000)
        if full is None or mic is None or tr not in ("gt2", "tr8") or teeth is None or lead is None or feed is None:
            return u.inv(tid, "BAD_FIELD")
        if (mic & (mic - 1)) != 0:
            return u.inv(tid, "BAD_FIELD")
        if tr == "gt2":
            if teeth < 1:
                return u.inv(tid, "BAD_FIELD")
            mm_rev = teeth * 2
        else:
            if lead < 1:
                return u.inv(tid, "BAD_FIELD")
            mm_rev = lead
        spr = full * mic
        return {"task_id": tid, "status": "valid", "transmission": tr, "steps_per_mm_milli": u.div_he(spr * 1000, mm_rev), "rotation_distance_milli": u.div_he(mm_rev * 1000, 1), "max_step_hz_milli": u.div_he(spr * feed * 1000, mm_rev * 60)}

    RENDER_FNS = {
        "mcu-pinmux-conflict-check": fn_pinmux_render,
        "modbus-register-map-lint": fn_modbus_render,
        "pcb-trace-width-ipc2221": fn_ipc2221_render,
        "pwm-timer-prescaler-calc": fn_pwm_render,
        "stepper-steps-per-mm": fn_stepper_render,
    }
    return RENDER_FNS


def _init_b2():
    def render_adc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sensor_bw_hz", "adc_rate_hz", "r_ohm", "c_pf", "bits", "acq_ns", "dma_block_samples")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        sb = u.int_in(d.get("sensor_bw_hz"), 1, 5000000)
        ad = u.int_in(d.get("adc_rate_hz"), 1000, 10000000)
        r = u.int_in(d.get("r_ohm"), 100, 100000)
        c = u.int_in(d.get("c_pf"), 1, 10000)
        bits = u.int_in(d.get("bits"), 6, 24)
        acq = u.int_in(d.get("acq_ns"), 1, 1000000)
        blk = u.int_in(d.get("dma_block_samples"), 1, 65536)
        if sb is None or ad is None or r is None or c is None or bits is None or acq is None or blk is None:
            return u.inv(tid, "range")
        fc = u.div_he(1000000000000000, 6283 * r * c)
        if fc < 1:
            fc = 1
        nyq = ad // 2
        den = fc * fc
        num = den + nyq * nyq
        n100 = pow(num, 100)
        d100 = pow(den, 100)
        q = n100 // d100
        k = len(str(q)) - 1 if q > 0 else 0
        if pow(num, 200) > pow(den, 200) * pow(10, 2 * k + 1):
            k += 1
        elif pow(num, 200) == pow(den, 200) * pow(10, 2 * k + 1):
            if k % 2 != 0:
                k += 1
        req_ns = (r * c * (bits + 1) * 693147 + 999999999) // 1000000000
        irq = u.div_he(ad, blk)
        return {"task_id": tid, "status": "valid", "rc_cutoff_hz": fc, "nyquist_hz": nyq,
                "nyquist_atten_db_x10": k, "required_settle_ns": req_ns,
                "settle_ok": acq >= req_ns, "dma_irq_rate_hz": irq}

    def render_at(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cmd", "urc_count", "payload_len", "crlf_split_at", "max_line")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        cmd = u.str_id(d.get("cmd"), 40)
        urc = u.int_in(d.get("urc_count"), 0, 32)
        pl = u.int_in(d.get("payload_len"), 0, 4096)
        split = u.int_in(d.get("crlf_split_at"), 0, 4096)
        ml = u.int_in(d.get("max_line"), 8, 65536)
        if cmd is None or urc is None or pl is None or split is None or ml is None:
            return u.inv(tid, "range")
        header = len(cmd) + 2
        frame = pl + 4
        total = header + frame * (urc + 1)
        return {"task_id": tid, "status": "valid", "header_bytes": header,
                "payload_frame_bytes": frame, "frame_count": urc + 2,
                "total_wire_bytes": total, "max_line_bytes": ml,
                "overflow": frame > ml,
                "crlf_split_crossing": split <= total and split % 3 == 1}

    def render_bacnet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        types = {"AI", "AO", "AV", "BI", "BO", "BV"}
        units = {"degC", "degF", "percent", "Pa", "kPa", "m3/h", "V", "A", "kW", "kWh", "ppm"}
        items = []
        if "points" in d and d["points"] is not None:
            raw = d["points"]
            if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "bad_points")
            for p in raw:
                if not isinstance(p, dict):
                    return u.inv(tid, "bad_points")
                ot = p.get("object_type")
                if not isinstance(ot, str) or ot not in types:
                    return u.inv(tid, "bad_object_type")
                inst = u.int_in(p.get("instance"), 0, 4194303)
                if inst is None:
                    return u.inv(tid, "bad_instance")
                unit = p.get("unit")
                if not isinstance(unit, str) or unit not in units:
                    return u.inv(tid, "bad_unit")
                cov = u.int_in(p.get("cov_deadband"), 0, 10000)
                if cov is None:
                    return u.inv(tid, "bad_cov")
                den = u.int_in(p.get("scale_den"), -100000, 100000)
                if den is None:
                    return u.inv(tid, "bad_scale")
                if den == 0:
                    return u.inv(tid, "zero_scale_den")
                items.append((ot, inst, cov, den))
        elif "points_csv" in d and d["points_csv"] is not None:
            raw = d["points_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            hdr = ("object_type", "instance", "unit", "cov_deadband", "scale_den")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            rows = list(rows)
            if rows and [str(x) for x in rows[0]] == list(hdr):
                rows = rows[1:]
            if len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_points")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_points")
                ot = row[0]
                if not isinstance(ot, str) or ot not in types:
                    return u.inv(tid, "bad_object_type")
                inst = u.csv_int(row[1], 0, 4194303)
                if inst is None:
                    return u.inv(tid, "bad_instance")
                unit = row[2]
                if not isinstance(unit, str) or unit not in units:
                    return u.inv(tid, "bad_unit")
                cov = u.csv_int(row[3], 0, 10000)
                if cov is None:
                    return u.inv(tid, "bad_cov")
                den = u.csv_int(row[4], -100000, 100000)
                if den is None:
                    return u.inv(tid, "bad_scale")
                if den == 0:
                    return u.inv(tid, "zero_scale_den")
                items.append((ot, inst, cov, den))
        else:
            return u.need(tid, ["points"])
        seen = set()
        for ot, inst, cov, den in items:
            key = (ot, inst)
            if key in seen:
                return u.inv(tid, "duplicate_object_id")
            seen.add(key)
        return {"task_id": tid, "status": "valid", "point_count": len(items),
                "unique_ids": len(seen), "max_cov_deadband": max(x[2] for x in items),
                "min_scale_den": min(x[3] for x in items)}

    def render_ble(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("adv_interval_ms", "tx_dbm", "payload_bytes", "tx_current_ma", "tx_time_us", "sleep_ua", "scan_interval_ms")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        iv = u.int_in(d.get("adv_interval_ms"), 20, 10240)
        dbm = u.int_in(d.get("tx_dbm"), -40, 10)
        pb = u.int_in(d.get("payload_bytes"), 0, 255)
        ma = u.int_in(d.get("tx_current_ma"), 1, 80)
        tu = u.int_in(d.get("tx_time_us"), 1, 5000)
        sl = u.int_in(d.get("sleep_ua"), 0, 100)
        scan = u.int_in(d.get("scan_interval_ms"), 10, 10240)
        if None in (iv, dbm, pb, ma, tu, sl, scan):
            return u.inv(tid, "range")
        if (iv * 8) % 5 != 0:
            return u.inv(tid, "bad_slot_units")
        slots = u.div_he(iv * 8, 5)
        charge = u.div_he(3 * ma * tu, 1000)
        avg = u.div_he(charge * 1000, iv) + sl
        return {"task_id": tid, "status": "valid", "slot_units": slots,
                "tx_event_charge_uc": charge, "avg_total_ua": avg,
                "adv_cap_ok": pb <= 31, "worst_scan_lag_ms": iv + scan}

    def render_bms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("chemistry", "series_count", "cell_ov_mv", "cell_uv_mv", "balance_delta_mv", "shunt_mohm", "adc_lsb_uv", "jeita_temp_c")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        chem = u.str_id(d.get("chemistry"), 20)
        ser = u.int_in(d.get("series_count"), 1, 32)
        ov = u.int_in(d.get("cell_ov_mv"), 3000, 4500)
        uv = u.int_in(d.get("cell_uv_mv"), 2000, 3500)
        bal = u.int_in(d.get("balance_delta_mv"), 1, 100)
        sh = u.int_in(d.get("shunt_mohm"), 1, 100)
        lsb = u.int_in(d.get("adc_lsb_uv"), 10, 1000)
        temp = u.int_in(d.get("jeita_temp_c"), -20, 60)
        if None in (chem, ser, ov, uv, bal, sh, lsb, temp):
            return u.inv(tid, "range")
        if chem not in ("li-ion", "lifepo4", "nmc", "lfp"):
            return u.inv(tid, "bad_chemistry")
        if ov <= uv:
            return u.inv(tid, "bad_voltage_order")
        if temp < 0 or temp > 50:
            pct = 0
        elif temp < 5:
            pct = 20
        elif temp < 10:
            pct = 50
        elif temp <= 45:
            pct = 100
        elif temp <= 50:
            pct = 50
        else:
            pct = 0
        return {"task_id": tid, "status": "valid", "pack_ov_mv": ser * ov,
                "pack_uv_mv": ser * uv, "balance_delta_mv": bal,
                "ma_per_lsb_x1000": u.div_he(lsb * 1000, sh),
                "jeita_charge_pct": pct, "jeita_ok": pct > 0}

    RENDER_FNS = {
        "sw-fw-adc-antialias-rc-calc": render_adc,
        "sw-fw-at-modem-parser-vectors": render_at,
        "sw-fw-bacnet-dnp3-point-lint": render_bacnet,
        "sw-fw-ble-adv-interval-power-calc": render_ble,
        "sw-fw-bms-cell-cutoff-lut": render_bms,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_bom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("bom_csv") is None and d.get("bom") is None:
            miss.append("bom_csv")
        for k in ("build_qty", "attrition_pct"):
            if d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        bq = u.int_in(d.get("build_qty"), 1, 1000000)
        ap = u.int_in(d.get("attrition_pct"), 0, 100)
        if bq is None or ap is None:
            return u.inv(tid, "bad_input")
        rows = []
        raw = d.get("bom_csv")
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            pr = u.parse_csv(raw, ("ref", "mpn", "val", "pkg", "qty", "dnp", "nrnd"), max_rows=50)
            if pr is None:
                return u.inv(tid, "bad_input")
            for r in pr:
                if not isinstance(r, list) or len(r) != 7:
                    return u.inv(tid, "bad_input")
                rf = u.str_id(r[0])
                mp = u.str_id(r[1])
                vv = u.str_id(r[2])
                pk = u.str_id(r[3])
                qt = u.csv_int(r[4], 1, 1000)
                dp = u.csv_bool(r[5])
                nn = u.csv_bool(r[6])
                if None in (rf, mp, vv, pk, qt, dp, nn):
                    return u.inv(tid, "bad_input")
                rows.append((rf, mp, vv, pk, qt, dp, nn))
        else:
            bm = d.get("bom")
            if not isinstance(bm, list) or not bm:
                return u.inv(tid, "bad_input")
            for it in bm:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                rf = u.str_id(it.get("ref"))
                mp = u.str_id(it.get("mpn"))
                vv = u.str_id(it.get("val", it.get("value")))
                pk = u.str_id(it.get("pkg", it.get("package")))
                qt = u.int_in(it.get("qty"), 1, 1000)
                dp = it.get("dnp")
                nn = it.get("nrnd")
                if isinstance(dp, str):
                    dp = u.csv_bool(dp)
                elif not isinstance(dp, bool):
                    dp = None
                if isinstance(nn, str):
                    nn = u.csv_bool(nn)
                elif not isinstance(nn, bool):
                    nn = None
                if None in (rf, mp, vv, pk, qt, dp, nn):
                    return u.inv(tid, "bad_input")
                rows.append((rf, mp, vv, pk, qt, dp, nn))
        seen = set()
        groups = {}
        total = 0
        for rf, mp, vv, pk, qt, dp, nn in rows:
            parts = [x.strip() for x in rf.split("/") if x.strip()]
            if len(parts) != qt:
                return u.inv(tid, "bad_input")
            for p in parts:
                if p in seen:
                    return u.inv(tid, "bad_input")
                seen.add(p)
            total += qt
            key = (mp, vv, pk)
            if key not in groups:
                groups[key] = [0, False, False]
            groups[key][0] += qt
            groups[key][1] = groups[key][1] or dp
            groups[key][2] = groups[key][2] or nn
        out = []
        torder = 0
        for key in sorted(groups):
            qt, dp, nn = groups[key]
            oq = 0 if dp else u.div_he(qt * bq * (100 + ap), 100)
            torder += oq
            out.append({"mpn": key[0], "value": key[1], "package": key[2], "qty": qt, "order_qty": oq, "dnp": dp, "nrnd": nn})
        return {"task_id": tid, "status": "valid", "groups": out, "total_designators": total, "total_order_qty": torder}

    def fn_render_ota(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("image_hex", "magic_hex", "version", "min_version") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ih = u.str_id(d.get("image_hex"), 80)
        mh = u.str_id(d.get("magic_hex"), 80)
        ver = u.int_in(d.get("version"), 0, 65535)
        minv = u.int_in(d.get("min_version"), 1, 65535)
        if ih is None or mh is None or ver is None or minv is None:
            return u.inv(tid, "bad_input")
        if len(ih) < 32 or len(ih) % 2 != 0 or len(ih) > 80 or len(mh) != 8:
            return u.inv(tid, "bad_input")
        if any(c not in "0123456789abcdefABCDEF" for c in ih + mh):
            return u.inv(tid, "bad_input")
        try:
            ba = bytearray(_hex_to_bytes(ih))
            mb = _hex_to_bytes(mh)
        except Exception:
            return u.inv(tid, "bad_input")
        if len(ba) < 16 or bytes(ba[:4]) != mb or ver < minv:
            return u.inv(tid, "bad_input")
        class _PureZlib:
            @staticmethod
            def crc32(data: bytes, value: int = 0) -> int:
                c = (value ^ 0xFFFFFFFF) & 0xFFFFFFFF
                for b in data:
                    c ^= b
                    for _ in range(8):
                        c = (c >> 1) ^ 0xEDB88320 if (c & 1) else (c >> 1)
                return (c ^ 0xFFFFFFFF) & 0xFFFFFFFF

        zlib = _PureZlib()
        v1 = bytearray(ba[:-1])
        v2 = bytearray(ba)
        v2[0] ^= 1
        v3 = bytearray(ba)
        v3[4:6] = (minv - 1).to_bytes(2, "big")
        v4 = bytearray(ba)
        v4[-1] ^= 1
        v5 = bytearray(ba)
        v5[6] ^= 0x80
        defs = [("bad_crc", v5), ("bad_ecdsa", v4), ("bitflip_magic", v2), ("truncated_payload", v1), ("version_rollback", v3)]
        vecs = []
        for cls, img in defs:
            vecs.append({"class": cls, "image_hex": bytes(img).hex(), "bytes": len(img), "crc32": zlib.crc32(bytes(img)) & 0xffffffff})
        return {"task_id": tid, "status": "valid", "version": ver, "min_version": minv, "vectors": vecs, "classes": [c for c, _ in defs]}

    def fn_render_bor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("bor_falling_mv", "bor_tol_mv", "vprog_min_mv", "ripple_mv")
        miss = [k for k in keys if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        bf = u.int_in(d.get("bor_falling_mv"), 500, 6000)
        bt = u.int_in(d.get("bor_tol_mv"), 0, 2000)
        vp = u.int_in(d.get("vprog_min_mv"), 500, 6000)
        rp = u.int_in(d.get("ripple_mv"), 0, 2000)
        if bf is None or bt is None or vp is None or rp is None:
            return u.inv(tid, "bad_input")
        worst = bf - bt
        if worst < 0:
            return u.inv(tid, "bad_input")
        reqd = vp + rp
        margin = worst - reqd
        return {"task_id": tid, "status": "valid", "bor_worst_mv": worst, "required_vdd_mv": reqd, "margin_mv": margin, "passed": margin > 0}

    def fn_render_buck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("vin_mv", "vout_mv", "iload_ma", "fsw_khz", "l_uh", "isat_ma")
        miss = [k for k in keys if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        vin = u.int_in(d.get("vin_mv"), 1000, 60000)
        vout = u.int_in(d.get("vout_mv"), 100, 60000)
        il = u.int_in(d.get("iload_ma"), 1, 20000)
        fs = u.int_in(d.get("fsw_khz"), 10, 5000)
        lu = u.int_in(d.get("l_uh"), 1, 10000)
        isat = u.int_in(d.get("isat_ma"), 1, 50000)
        if None in (vin, vout, il, fs, lu, isat) or vout >= vin:
            return u.inv(tid, "bad_input")
        di = u.div_he(vout * (vin - vout) * 1000, vin * lu * fs)
        peak = il + u.div_he(di, 2)
        from math import isqrt
        n = 12 * il * il + di * di
        den = 12
        r = isqrt(n // den)
        while (r + 1) * (r + 1) * den <= n:
            r += 1
        while r * r * den > n:
            r -= 1
        left = (2 * r + 1) * (2 * r + 1) * den
        right = 4 * n
        if left < right:
            rms = r + 1
        elif left > right:
            rms = r
        else:
            rms = r if r % 2 == 0 else r + 1
        req = (peak * 130 + 99) // 100
        return {"task_id": tid, "status": "valid", "delta_i_ma": di, "peak_i_ma": peak, "rms_i_ma": rms, "isat_ma": isat, "required_isat_ma": req, "headroom_ok": isat >= req}

    def fn_render_cbits(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("source") is None:
            return u.need(tid, ["source"])
        src = d.get("source")
        if type(src) is not str or not src.strip() or len(src) > 1000 or any((ord(c) < 32 and c not in "\n\r\t") or ord(c) == 127 for c in src):
            return u.inv(tid, "bad_input")
        wp = d.get("wire_protocol", False)
        if isinstance(wp, str):
            wp = u.csv_bool(wp)
        elif not isinstance(wp, bool):
            wp = None
        if wp is None:
            return u.inv(tid, "bad_input")
        import re
        pat = re.compile(r'\b(unsigned\s+int|signed\s+int|unsigned\s+char|signed\s+char|unsigned\s+short|signed\s+short|unsigned\s+long|signed\s+long|unsigned|signed|int|char|short|long|uint8_t|int8_t|uint16_t|int16_t|uint32_t|int32_t|uint64_t|int64_t)\s+([A-Za-z_]\w*)\s*:\s*(\d+)\s*;')
        findings = []
        n = 0
        off = 0
        for ln, line in enumerate(src.splitlines(), 1):
            for m in pat.finditer(line):
                typ = " ".join(m.group(1).split())
                name = m.group(2)
                bits = int(m.group(3))
                if bits < 1 or bits > 128:
                    return u.inv(tid, "bad_input")
                n += 1
                if not (typ.startswith("unsigned") or typ.startswith("uint")):
                    findings.append({"line": ln, "field": name, "rule": "signed_bitfield", "bits": bits})
                if bits > 8 or ((off % 8) + bits > 8):
                    findings.append({"line": ln, "field": name, "rule": "storage_straddle", "bits": bits})
                if wp:
                    findings.append({"line": ln, "field": name, "rule": "wire_mask_required", "bits": bits})
                off += bits
        findings.sort(key=lambda x: (x["line"], x["rule"], x["field"]))
        return {"task_id": tid, "status": "valid", "bitfield_count": n, "findings": findings,
                "signed_count": sum(1 for f in findings if f["rule"] == "signed_bitfield"),
                "straddle_count": sum(1 for f in findings if f["rule"] == "storage_straddle"),
                "wire_count": sum(1 for f in findings if f["rule"] == "wire_mask_required")}

    RENDER_FNS = {
        "sw-fw-bom-consolidation-attrition": fn_render_bom,
        "sw-fw-boot-fault-injection-vecs": fn_render_ota,
        "sw-fw-brownout-flash-voltage-qa": fn_render_bor,
        "sw-fw-buck-inductor-ripple-calc": fn_render_buck,
        "sw-fw-c-bitfield-portability-lint": fn_render_cbits,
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
