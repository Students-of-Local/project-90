#!/usr/bin/env python3
"""Clean-room independent verifier for ble-gatt-profile-lint."""
from __future__ import annotations
import re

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

    def fn_check_gatt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in REQ_FIELDS[tid]:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        raw_uuid = u.str_id(d.get("uuid"), 40)
        if raw_uuid is None or not UUID_RE.match(raw_uuid):
            return u.inv(tid, "bad_uuid")
        hs = d.get("char_handles")
        ps = d.get("char_props")
        if type(hs) is not list or type(ps) is not list:
            return u.inv(tid, "bad_lists")
        n = len(hs)
        if n == 0 or n > 16 or len(ps) != n:
            return u.inv(tid, "bad_length")
        uniq = {}
        hs_clean = []
        for v in hs:
            if type(v) is not int or v < 1 or v > 65535:
                return u.inv(tid, "bad_handle")
            if v in uniq:
                return u.inv(tid, "duplicate_handle")
            uniq[v] = 1
            hs_clean.append(v)
        ps_clean = []
        for v in ps:
            if type(v) is not int or v < 0 or v > 7:
                return u.inv(tid, "bad_props")
            if v == 0:
                return u.inv(tid, "no_props")
            if (v & 5) == 5:
                return u.inv(tid, "bad_prop_combo")
            ps_clean.append(v)
        hs_clean.sort()
        return {"task_id": tid, "status": "valid", "uuid": raw_uuid.lower(), "count": n,
                "handles": hs_clean, "props": ps_clean, "mtu_ok": True}

    def fn_check_can(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in REQ_FIELDS[tid]:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        mid = u.int_in(d.get("msg_id"), 0, 0x1FFFFFFF)
        if mid is None:
            return u.inv(tid, "bad_msg_id")
        dlc = u.int_in(d.get("dlc"), 0, 8)
        if dlc is None:
            return u.inv(tid, "bad_dlc")
        sigs = d.get("signals")
        if type(sigs) is not list or not sigs or len(sigs) > 64:
            return u.inv(tid, "bad_signals")
        used = 0
        seen = set()
        for s in sigs:
            if type(s) is not dict or len(s) != 4 or "name" not in s or "start" not in s or "length" not in s or "motorola" not in s:
                return u.inv(tid, "bad_signal")
            nm = u.str_id(s.get("name"), 32)
            if nm is None or nm in seen:
                return u.inv(tid, "bad_signal_name")
            seen.add(nm)
            st = u.int_in(s.get("start"), 0, 63)
            ln = u.int_in(s.get("length"), 1, 64)
            if st is None or ln is None or type(s.get("motorola")) is not bool:
                return u.inv(tid, "bad_signal")
            if st + ln > 8 * dlc:
                return u.inv(tid, "out_of_bounds")
            mask = ((1 << ln) - 1) << st
            if used & mask != 0:
                return u.inv(tid, "overlap")
            used = used | mask
        bits = bin(used).count("1")
        return {"task_id": tid, "status": "valid", "msg_id": mid, "dlc": dlc,
                "bitmap_hex": format(used, "016x"), "bits_used": bits,
                "signal_count": len(sigs), "free_bits": 8 * dlc - bits}

    def fn_check_i2c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in REQ_FIELDS[tid]:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        sensors = d.get("sensors")
        if type(sensors) is not list or not sensors or len(sensors) > 32:
            return u.inv(tid, "bad_sensors")
        seen = set()
        addrs = []
        for s in sensors:
            if type(s) is not dict or len(s) != 2 or "name" not in s or "addr" not in s:
                return u.inv(tid, "bad_sensor")
            nm = u.str_id(s.get("name"), 32)
            if nm is None:
                return u.inv(tid, "bad_sensor_name")
            ad = u.int_in(s.get("addr"), 8, 119)
            if ad is None:
                return u.inv(tid, "bad_addr")
            if ad in seen:
                return u.inv(tid, "collision")
            seen.add(ad)
            addrs.append(ad)
        bus_uv = u.int_in(d.get("bus_uv"), 1000000, 5500000)
        rtot = u.int_in(d.get("r_total_ohm"), 100, 100000)
        cap = u.int_in(d.get("bus_farad"), 1, 1000000000)
        if bus_uv is None or rtot is None or cap is None:
            return u.inv(tid, "bad_elec")
        addrs.sort()
        return {"task_id": tid, "status": "valid", "addrs": addrs, "count": len(addrs),
                "r_min_ohm": u.div_he(bus_uv, 3000), "r_max_ohm": u.div_he(bus_uv, 300),
                "rise_ns": u.div_he(8473 * rtot * cap, 10000000),
                "rc_us": u.div_he(rtot * cap, 1000000)}

    def fn_check_batt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in REQ_FIELDS[tid]:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        s = u.int_in(d.get("sleep_ua"), 0, 10000000)
        a = u.int_in(d.get("active_ma_x1000"), 0, 1000000000)
        dy = u.int_in(d.get("duty_permille"), 1, 999)
        m = u.int_in(d.get("battery_mah"), 1, 1000000)
        if s is None or a is None or dy is None or m is None:
            return u.inv(tid, "bad_nums")
        avg = u.div_he(s * (1000 - dy) + a * dy, 1000)
        if avg <= 0:
            return u.inv(tid, "bad_nums")
        usable_uah = u.div_he(m * 1000 * 85, 100)
        hrs = u.div_he(usable_uah, avg)
        return {"task_id": tid, "status": "valid", "avg_ua": avg, "usable_mah": u.div_he(m * 85, 100),
                "hours": hrs, "days": u.div_he(hrs, 24), "years": u.div_he(u.div_he(hrs, 24), 365)}

    def fn_check_linker(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in REQ_FIELDS[tid]:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        parts = {}
        for k in ("text_bytes", "rodata_bytes", "data_bytes", "bss_bytes"):
            v = u.int_in(d.get(k), 0, 100000000)
            if v is None:
                return u.inv(tid, "bad_section")
            parts[k] = v
        fb = u.int_in(d.get("flash_bytes"), 1024, 1000000000)
        rb = u.int_in(d.get("ram_bytes"), 1024, 1000000000)
        if fb is None or rb is None:
            return u.inv(tid, "bad_caps")
        flash = parts["text_bytes"] + parts["rodata_bytes"] + parts["data_bytes"]
        ram = parts["data_bytes"] + parts["bss_bytes"]
        if flash > fb:
            return u.inv(tid, "flash_overflow")
        if ram > rb:
            return u.inv(tid, "ram_overflow")
        return {"task_id": tid, "status": "valid", "flash_used": flash, "ram_used": ram,
                "flash_pct": u.div_he(flash * 10000, fb), "ram_pct": u.div_he(ram * 10000, rb),
                "flash_free": fb - flash, "ram_free": rb - ram}

    CHECK_FNS = {
        "ble-gatt-profile-lint": fn_check_gatt,
        "can-dbc-bitpack-audit": fn_check_can,
        "i2c-bus-address-audit": fn_check_i2c,
        "iot-battery-life-budget": fn_check_batt,
        "linker-flash-ram-budget": fn_check_linker,
    }
    return CHECK_FNS


def _init_b1():
    def fn_pinmux_check(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        missing = []
        for k in ("mcu", "assignments"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d.keys():
            if k != "mcu" and k != "assignments":
                return u.inv(tid, "UNKNOWN_FIELD")
        mcu = u.str_id(d["mcu"])
        if mcu is None or mcu not in ("stm32", "esp32", "rp2040"):
            return u.inv(tid, "BAD_MCU")
        arr = d["assignments"]
        if not isinstance(arr, list) or not (1 <= len(arr) <= 64):
            return u.inv(tid, "BAD_ASSIGNMENTS")
        used = set()
        norm = []
        for row in arr:
            if not isinstance(row, dict):
                return u.inv(tid, "BAD_ASSIGNMENT")
            for k in ("pin", "signal", "af"):
                if k not in row:
                    return u.inv(tid, "BAD_ASSIGNMENT")
            p = u.str_id(row["pin"])
            s = u.str_id(row["signal"])
            a = u.int_in(row["af"], 0, 15)
            if p is None or s is None or a is None:
                return u.inv(tid, "BAD_ASSIGNMENT")
            valid_pin = False
            if mcu == "stm32" and len(p) >= 3 and p[0] == "P" and p[1] in "ABCDEFG" and u.digits(p[2:]):
                valid_pin = 0 <= int(p[2:]) <= 15
            elif mcu == "esp32" and p.startswith("GPIO") and u.digits(p[4:]):
                valid_pin = 0 <= int(p[4:]) <= 39
            elif mcu == "rp2040" and p.startswith("GP") and u.digits(p[2:]):
                valid_pin = 0 <= int(p[2:]) <= 29
            if not valid_pin:
                return u.inv(tid, "BAD_PIN")
            if not s.startswith(("SPI", "I2C", "UART", "PWM", "ADC")):
                return u.inv(tid, "BAD_SIGNAL")
            if p in used:
                return u.inv(tid, "PIN_CONFLICT")
            used.add(p)
            norm.append({"pin": p, "signal": s, "af": a})
        return {"task_id": tid, "status": "valid", "mcu": mcu, "assignments": norm, "pin_count": len(norm)}

    def fn_modbus_check(tid, d, u):
        def crc(data):
            v = 0xFFFF
            for b in data:
                v = v ^ b
                for _ in range(8):
                    v = ((v >> 1) ^ 0xA001) if (v & 1) else (v >> 1)
            return v & 0xFFFF

        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if d.get("unit") is None:
            return u.need(tid, ["unit"])
        for k in d.keys():
            if k not in ("unit", "registers", "register_csv"):
                return u.inv(tid, "UNKNOWN_FIELD")
        unit = u.int_in(d.get("unit"), 0, 255)
        if unit is None:
            return u.inv(tid, "BAD_UNIT")
        regs = []
        if d.get("register_csv") is not None:
            raw = d.get("register_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            rows = u.parse_csv(raw, ("addr", "type", "count", "scale", "ro"), max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "BAD_CSV")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "BAD_CSV_ROW")
                a = u.csv_int(row[0], 0, 65535)
                ty = row[1].strip() if isinstance(row[1], str) else None
                if ty not in ("u16", "s16", "u32", "s32"):
                    return u.inv(tid, "BAD_TYPE")
                c = u.csv_int(row[2], 1, 16)
                sc = u.csv_int(row[3], 1, 10000)
                ro = u.csv_bool(row[4])
                if a is None or c is None or sc is None or ro is None:
                    return u.inv(tid, "BAD_CSV_ROW")
                regs.append({"addr": a, "type": ty, "count": c, "scale": sc, "ro": ro})
        elif d.get("registers") is not None:
            raw = d.get("registers")
            if not isinstance(raw, list) or not (1 <= len(raw) <= 50):
                return u.inv(tid, "BAD_REGISTERS")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "BAD_REGISTER")
                for k in ("addr", "type", "count", "scale", "ro"):
                    if k not in item:
                        return u.inv(tid, "BAD_REGISTER")
                a = u.int_in(item["addr"], 0, 65535)
                ty = item["type"]
                if not isinstance(ty, str) or ty not in ("u16", "s16", "u32", "s32"):
                    return u.inv(tid, "BAD_TYPE")
                c = u.int_in(item["count"], 1, 16)
                sc = u.int_in(item["scale"], 1, 10000)
                ro = item["ro"]
                if a is None or c is None or sc is None or not isinstance(ro, bool):
                    return u.inv(tid, "BAD_REGISTER")
                regs.append({"addr": a, "type": ty, "count": c, "scale": sc, "ro": ro})
        else:
            return u.need(tid, ["registers"])
        total = 0
        spans = []
        for r in regs:
            per = 1 if r["type"] in ("u16", "s16") else 2
            sp = per * r["count"]
            en = r["addr"] + sp
            if en > 65536:
                return u.inv(tid, "ADDR_RANGE")
            total += sp
            spans.append((r["addr"], en))
        spans.sort()
        last_end = -1
        for st, en in spans:
            if st < last_end:
                return u.inv(tid, "ADDR_OVERLAP")
            if en > last_end:
                last_end = en
        sregs = sorted(regs, key=lambda x: (x["addr"], x["type"], x["count"], x["scale"], x["ro"]))
        frames = []
        for frame in ([0x01, 0x03, 0x00, 0x00, 0x00, 0x01], [0x01, 0x06, 0x00, 0x01, 0x00, 0x03]):
            hx = "".join(format(b, "02X") for b in frame)
            c = crc(frame)
            frames.append(hx + ":" + format(c & 0xFF, "02X") + format((c >> 8) & 0xFF, "02X"))
        return {"task_id": tid, "status": "valid", "unit": unit, "register_count": len(sregs), "total_regs": total, "registers": sregs, "crc16_test": frames}

    def fn_ipc2221_check(tid, d, u):
        def nth_root(val, exp):
            if val < 2:
                return val
            x = 1 << ((val.bit_length() + exp - 1) // exp)
            while True:
                nx = ((exp - 1) * x + val // (x ** (exp - 1))) // exp
                if nx >= x:
                    return x
                x = nx

        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("current_ma", "temp_rise_c", "copper_half_oz", "layer")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        for k in d.keys():
            if k not in req:
                return u.inv(tid, "UNKNOWN_FIELD")
        cur = u.int_in(d.get("current_ma"), 1, 200000)
        tr = u.int_in(d.get("temp_rise_c"), 1, 1000)
        hz = u.int_in(d.get("copper_half_oz"), 1, 16)
        layer = u.str_id(d.get("layer"))
        if cur is None or tr is None or hz is None or layer not in ("external", "internal"):
            return u.inv(tid, "BAD_FIELD")
        S = 1000000
        k_scl = 48000 if layer == "external" else 24000
        dt_scl = nth_root((tr ** 11) * (S ** 25), 25)
        q_scl = (cur * (S ** 2) * 1000) // (k_scl * dt_scl)
        area_scl = nth_root((q_scl ** 40) // (S ** 11), 29)
        thick_scl = (689 * hz * S) // 1000
        width_scl = (area_scl * S) // thick_scl
        return {"task_id": tid, "status": "valid", "layer": layer, "area_mil2_milli": u.div_he(area_scl, 1000), "width_mil_milli": u.div_he(width_scl, 1000), "width_mm_micro": u.div_he(width_scl * 25400, S)}

    def fn_pwm_check(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("clock_hz", "target_hz", "timer_bits", "resolution_bits")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        for k in d.keys():
            if k not in req:
                return u.inv(tid, "UNKNOWN_FIELD")
        clk = u.int_in(d.get("clock_hz"), 1000, 500000000)
        tgt = u.int_in(d.get("target_hz"), 1, 100000000)
        bits = u.int_in(d.get("timer_bits"), 8, 32)
        res = u.int_in(d.get("resolution_bits"), 1, 32)
        if clk is None or tgt is None or bits is None or res is None:
            return u.inv(tid, "BAD_FIELD")
        if bits not in (16, 32) or res > bits or tgt > clk:
            return u.inv(tid, "BAD_FIELD")
        max_ap = 1 << bits
        min_ap = 1 << res
        max_n = clk // (tgt * min_ap) + 2
        if max_n > 65536:
            max_n = 65536
        if max_n < 1:
            return u.inv(tid, "NO_SOLUTION")
        chosen_n = 0
        chosen_ap = 0
        chosen_d = 0
        chosen_diff = 0
        found = False
        for n in range(1, max_n + 1):
            q = clk // (tgt * n)
            for raw_ap in (min_ap, max_ap, q - 1, q, q + 1):
                ap = min_ap if raw_ap < min_ap else (max_ap if raw_ap > max_ap else raw_ap)
                dd = n * ap
                diff = abs(clk - tgt * dd)
                better = False
                if not found:
                    better = True
                else:
                    left = diff * chosen_d
                    right = chosen_diff * dd
                    if left < right:
                        better = True
                    elif left == right:
                        if dd < chosen_d or (dd == chosen_d and n < chosen_n):
                            better = True
                if better:
                    found = True
                    chosen_n = n
                    chosen_ap = ap
                    chosen_d = dd
                    chosen_diff = diff
        if not found:
            return u.inv(tid, "NO_SOLUTION")
        return {"task_id": tid, "status": "valid", "psc": chosen_n - 1, "arr": chosen_ap - 1, "timer_bits": bits, "resolution_bits": res, "total_div": chosen_d, "actual_hz_milli": u.div_he(clk * 1000, chosen_d), "error_ppm": u.div_he(chosen_diff * 1000000, tgt * chosen_d)}

    def fn_stepper_check(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("full_steps_per_rev", "microsteps", "transmission", "pulley_teeth", "lead_mm", "max_feed_mm_min")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        for k in d.keys():
            if k not in req:
                return u.inv(tid, "UNKNOWN_FIELD")
        full = u.int_in(d.get("full_steps_per_rev"), 1, 2000)
        mic = u.int_in(d.get("microsteps"), 1, 256)
        tr = u.str_id(d.get("transmission"))
        teeth = u.int_in(d.get("pulley_teeth"), 0, 500)
        lead = u.int_in(d.get("lead_mm"), 0, 100)
        feed = u.int_in(d.get("max_feed_mm_min"), 1, 100000)
        if full is None or mic is None or tr not in ("gt2", "tr8") or teeth is None or lead is None or feed is None:
            return u.inv(tid, "BAD_FIELD")
        if mic & (mic - 1):
            return u.inv(tid, "BAD_FIELD")
        if tr == "gt2":
            if teeth <= 0:
                return u.inv(tid, "BAD_FIELD")
            mm_rev = teeth * 2
        else:
            if lead <= 0:
                return u.inv(tid, "BAD_FIELD")
            mm_rev = lead
        spr = full * mic
        return {"task_id": tid, "status": "valid", "transmission": tr, "steps_per_mm_milli": u.div_he(spr * 1000, mm_rev), "rotation_distance_milli": u.div_he(mm_rev * 1000, 1), "max_step_hz_milli": u.div_he(spr * feed * 1000, mm_rev * 60)}

    CHECK_FNS = {
        "mcu-pinmux-conflict-check": fn_pinmux_check,
        "modbus-register-map-lint": fn_modbus_check,
        "pcb-trace-width-ipc2221": fn_ipc2221_check,
        "pwm-timer-prescaler-calc": fn_pwm_check,
        "stepper-steps-per-mm": fn_stepper_check,
    }
    return CHECK_FNS


def _init_b2():
    def check_adc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("sensor_bw_hz", "adc_rate_hz", "r_ohm", "c_pf", "bits", "acq_ns", "dma_block_samples")
        miss = sorted(n for n in names if n not in d or d[n] is None)
        if miss:
            return u.need(tid, miss)
        sb = u.int_in(d.get("sensor_bw_hz"), 1, 5000000)
        ad = u.int_in(d.get("adc_rate_hz"), 1000, 10000000)
        r = u.int_in(d.get("r_ohm"), 100, 100000)
        c = u.int_in(d.get("c_pf"), 1, 10000)
        bits = u.int_in(d.get("bits"), 6, 24)
        acq = u.int_in(d.get("acq_ns"), 1, 1000000)
        blk = u.int_in(d.get("dma_block_samples"), 1, 65536)
        if None in (sb, ad, r, c, bits, acq, blk):
            return u.inv(tid, "range")
        fc = u.div_he(1000000000000000, 6283 * r * c)
        if fc < 1:
            fc = 1
        fnyq = ad // 2
        den = fc * fc
        num = den + fnyq * fnyq
        a100 = pow(num, 100) // pow(den, 100)
        k = len(str(a100)) - 1 if a100 > 0 else 0
        lft = pow(num, 200)
        rgt = pow(den, 200) * pow(10, 2 * k + 1)
        if lft > rgt or (lft == rgt and (k % 2 != 0)):
            k += 1
        need_ns = (r * c * (bits + 1) * 693147 + 999999999) // 1000000000
        return {"task_id": tid, "status": "valid", "rc_cutoff_hz": fc, "nyquist_hz": fnyq,
                "nyquist_atten_db_x10": k, "required_settle_ns": need_ns,
                "settle_ok": acq >= need_ns, "dma_irq_rate_hz": u.div_he(ad, blk)}

    def check_at(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cmd", "urc_count", "payload_len", "crlf_split_at", "max_line")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        cmd = u.str_id(d.get("cmd"), 40)
        urc = u.int_in(d.get("urc_count"), 0, 32)
        pl = u.int_in(d.get("payload_len"), 0, 4096)
        split = u.int_in(d.get("crlf_split_at"), 0, 4096)
        ml = u.int_in(d.get("max_line"), 8, 65536)
        if None in (cmd, urc, pl, split, ml):
            return u.inv(tid, "range")
        h = len(cmd) + 2
        f = pl + 4
        tot = h + f * (urc + 1)
        return {"task_id": tid, "status": "valid", "header_bytes": h,
                "payload_frame_bytes": f, "frame_count": urc + 2,
                "total_wire_bytes": tot, "max_line_bytes": ml,
                "overflow": f > ml, "crlf_split_crossing": split <= tot and split % 3 == 1}

    def check_bacnet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        types = {"AI", "AO", "AV", "BI", "BO", "BV"}
        units = {"degC", "degF", "percent", "Pa", "kPa", "m3/h", "V", "A", "kW", "kWh", "ppm"}
        rows_out = []
        if d.get("points") is not None:
            pts = d.get("points")
            if not isinstance(pts, list) or not (1 <= len(pts) <= 50):
                return u.inv(tid, "bad_points")
            for p in pts:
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
                rows_out.append((ot, inst, cov, den))
        elif d.get("points_csv") is not None:
            raw = d.get("points_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            hdr = ("object_type", "instance", "unit", "cov_deadband", "scale_den")
            parsed = u.parse_csv(raw, hdr, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            parsed = list(parsed)
            if parsed and [str(x) for x in parsed[0]] == list(hdr):
                parsed = parsed[1:]
            if not (1 <= len(parsed) <= 50):
                return u.inv(tid, "bad_points")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_points")
                ot = r[0]
                if not isinstance(ot, str) or ot not in types:
                    return u.inv(tid, "bad_object_type")
                inst = u.csv_int(r[1], 0, 4194303)
                if inst is None:
                    return u.inv(tid, "bad_instance")
                unit = r[2]
                if not isinstance(unit, str) or unit not in units:
                    return u.inv(tid, "bad_unit")
                cov = u.csv_int(r[3], 0, 10000)
                if cov is None:
                    return u.inv(tid, "bad_cov")
                den = u.csv_int(r[4], -100000, 100000)
                if den is None:
                    return u.inv(tid, "bad_scale")
                if den == 0:
                    return u.inv(tid, "zero_scale_den")
                rows_out.append((ot, inst, cov, den))
        else:
            return u.need(tid, ["points"])
        ids = set()
        for ot, inst, cov, den in rows_out:
            pair = (ot, inst)
            if pair in ids:
                return u.inv(tid, "duplicate_object_id")
            ids.add(pair)
        return {"task_id": tid, "status": "valid", "point_count": len(rows_out),
                "unique_ids": len(ids), "max_cov_deadband": max(a[2] for a in rows_out),
                "min_scale_den": min(a[3] for a in rows_out)}

    def check_ble(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("adv_interval_ms", "tx_dbm", "payload_bytes", "tx_current_ma", "tx_time_us", "sleep_ua", "scan_interval_ms")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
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
        q = u.div_he(3 * ma * tu, 1000)
        avg = u.div_he(q * 1000, iv) + sl
        return {"task_id": tid, "status": "valid", "slot_units": slots,
                "tx_event_charge_uc": q, "avg_total_ua": avg,
                "adv_cap_ok": pb <= 31, "worst_scan_lag_ms": iv + scan}

    def check_bms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("chemistry", "series_count", "cell_ov_mv", "cell_uv_mv", "balance_delta_mv", "shunt_mohm", "adc_lsb_uv", "jeita_temp_c")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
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
        else:
            pct = 50
        return {"task_id": tid, "status": "valid", "pack_ov_mv": ser * ov,
                "pack_uv_mv": ser * uv, "balance_delta_mv": bal,
                "ma_per_lsb_x1000": u.div_he(lsb * 1000, sh),
                "jeita_charge_pct": pct, "jeita_ok": pct > 0}

    CHECK_FNS = {
        "sw-fw-adc-antialias-rc-calc": check_adc,
        "sw-fw-at-modem-parser-vectors": check_at,
        "sw-fw-bacnet-dnp3-point-lint": check_bacnet,
        "sw-fw-ble-adv-interval-power-calc": check_ble,
        "sw-fw-bms-cell-cutoff-lut": check_bms,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_bom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        if d.get("bom_csv") is None and d.get("bom") is None:
            need.append("bom_csv")
        if d.get("build_qty") is None:
            need.append("build_qty")
        if d.get("attrition_pct") is None:
            need.append("attrition_pct")
        if need:
            return u.need(tid, need)
        bq = u.int_in(d.get("build_qty"), 1, 1000000)
        ap = u.int_in(d.get("attrition_pct"), 0, 100)
        if bq is None or ap is None:
            return u.inv(tid, "bad_input")
        recs = []
        raw = d.get("bom_csv")
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            prows = u.parse_csv(raw, ("ref", "mpn", "val", "pkg", "qty", "dnp", "nrnd"), max_rows=50)
            if prows is None:
                return u.inv(tid, "bad_input")
            for row in prows:
                if not isinstance(row, list) or len(row) != 7:
                    return u.inv(tid, "bad_input")
                rf, mp = u.str_id(row[0]), u.str_id(row[1])
                vv, pk = u.str_id(row[2]), u.str_id(row[3])
                qt = u.csv_int(row[4], 1, 1000)
                dp, nn = u.csv_bool(row[5]), u.csv_bool(row[6])
                if rf is None or mp is None or vv is None or pk is None or qt is None or dp is None or nn is None:
                    return u.inv(tid, "bad_input")
                recs.append((rf, mp, vv, pk, qt, dp, nn))
        else:
            src = d.get("bom")
            if not isinstance(src, list) or len(src) == 0:
                return u.inv(tid, "bad_input")
            for obj in src:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_input")
                rf, mp = u.str_id(obj.get("ref")), u.str_id(obj.get("mpn"))
                vv = u.str_id(obj.get("val", obj.get("value")))
                pk = u.str_id(obj.get("pkg", obj.get("package")))
                qt = u.int_in(obj.get("qty"), 1, 1000)
                dp = obj.get("dnp")
                nn = obj.get("nrnd")
                if isinstance(dp, str):
                    dp = u.csv_bool(dp)
                elif not isinstance(dp, bool):
                    dp = None
                if isinstance(nn, str):
                    nn = u.csv_bool(nn)
                elif not isinstance(nn, bool):
                    nn = None
                if rf is None or mp is None or vv is None or pk is None or qt is None or dp is None or nn is None:
                    return u.inv(tid, "bad_input")
                recs.append((rf, mp, vv, pk, qt, dp, nn))
        allrefs = []
        agg = {}
        tot = 0
        for rf, mp, vv, pk, qt, dp, nn in recs:
            parts = [x.strip() for x in rf.split("/") if x.strip()]
            if len(parts) != qt:
                return u.inv(tid, "bad_input")
            allrefs.extend(parts)
            tot += qt
            k = (mp, vv, pk)
            if k not in agg:
                agg[k] = [0, False, False]
            agg[k][0] += qt
            agg[k][1] = agg[k][1] or dp
            agg[k][2] = agg[k][2] or nn
        if len(allrefs) != len(set(allrefs)):
            return u.inv(tid, "bad_input")
        gl = []
        tord = 0
        for k in sorted(agg):
            qt, dp, nn = agg[k]
            oq = 0 if dp else u.div_he(qt * bq * (100 + ap), 100)
            tord += oq
            gl.append({"mpn": k[0], "value": k[1], "package": k[2], "qty": qt, "order_qty": oq, "dnp": dp, "nrnd": nn})
        return {"task_id": tid, "status": "valid", "groups": gl, "total_designators": tot, "total_order_qty": tord}

    def fn_check_ota(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("image_hex", "magic_hex", "version", "min_version"):
            if d.get(k) is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        ih = u.str_id(d.get("image_hex"), 80)
        mh = u.str_id(d.get("magic_hex"), 80)
        ver = u.int_in(d.get("version"), 0, 65535)
        minv = u.int_in(d.get("min_version"), 1, 65535)
        if ih is None or mh is None or ver is None or minv is None:
            return u.inv(tid, "bad_input")
        if len(ih) < 32 or len(ih) % 2 != 0 or len(ih) > 80 or len(mh) != 8:
            return u.inv(tid, "bad_input")
        if any(ch not in "0123456789abcdefABCDEF" for ch in ih + mh):
            return u.inv(tid, "bad_input")
        try:
            buf = bytearray(_hex_to_bytes(ih))
            magic = _hex_to_bytes(mh)
        except Exception:
            return u.inv(tid, "bad_input")
        if len(buf) < 16 or bytes(buf[:4]) != magic or ver < minv:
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
        trunc = bytearray(buf[:-1])
        bad_magic = bytearray(buf)
        bad_magic[0] = bad_magic[0] ^ 1
        rollback = bytearray(buf)
        rollback[4] = ((minv - 1) >> 8) & 0xff
        rollback[5] = (minv - 1) & 0xff
        bad_sig = bytearray(buf)
        bad_sig[len(bad_sig) - 1] = bad_sig[len(bad_sig) - 1] ^ 1
        bad_crc = bytearray(buf)
        bad_crc[6] = bad_crc[6] ^ 0x80
        vecs = []
        classes = []
        for cls, img in (("bad_crc", bad_crc), ("bad_ecdsa", bad_sig), ("bitflip_magic", bad_magic), ("truncated_payload", trunc), ("version_rollback", rollback)):
            classes.append(cls)
            vecs.append({"class": cls, "image_hex": bytes(img).hex(), "bytes": len(img), "crc32": zlib.crc32(bytes(img)) & 0xffffffff})
        return {"task_id": tid, "status": "valid", "version": ver, "min_version": minv, "vectors": vecs, "classes": classes}

    def fn_check_bor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("bor_falling_mv", "bor_tol_mv", "vprog_min_mv", "ripple_mv"):
            if d.get(k) is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        bf = u.int_in(d.get("bor_falling_mv"), 500, 6000)
        bt = u.int_in(d.get("bor_tol_mv"), 0, 2000)
        vp = u.int_in(d.get("vprog_min_mv"), 500, 6000)
        rp = u.int_in(d.get("ripple_mv"), 0, 2000)
        if bf is None or bt is None or vp is None or rp is None:
            return u.inv(tid, "bad_input")
        low = bf - bt
        if low < 0:
            return u.inv(tid, "bad_input")
        needv = vp + rp
        gap = low - needv
        return {"task_id": tid, "status": "valid", "bor_worst_mv": low, "required_vdd_mv": needv, "margin_mv": gap, "passed": gap > 0}

    def fn_check_buck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("vin_mv", "vout_mv", "iload_ma", "fsw_khz", "l_uh", "isat_ma"):
            if d.get(k) is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        vin = u.int_in(d.get("vin_mv"), 1000, 60000)
        vout = u.int_in(d.get("vout_mv"), 100, 60000)
        il = u.int_in(d.get("iload_ma"), 1, 20000)
        fs = u.int_in(d.get("fsw_khz"), 10, 5000)
        lu = u.int_in(d.get("l_uh"), 1, 10000)
        isat = u.int_in(d.get("isat_ma"), 1, 50000)
        if vin is None or vout is None or il is None or fs is None or lu is None or isat is None or vout >= vin:
            return u.inv(tid, "bad_input")
        delta = u.div_he(vout * (vin - vout) * 1000, vin * lu * fs)
        peak = il + u.div_he(delta, 2)
        from math import isqrt
        num = 12 * il * il + delta * delta
        dnm = 12
        q = isqrt(num // dnm)
        while (q + 1) * (q + 1) * dnm <= num:
            q += 1
        while q * q * dnm > num:
            q -= 1
        a = (2 * q + 1) * (2 * q + 1) * dnm
        b = 4 * num
        if a < b:
            rms = q + 1
        elif a > b:
            rms = q
        else:
            rms = q if q % 2 == 0 else q + 1
        req = (peak * 130 + 99) // 100
        return {"task_id": tid, "status": "valid", "delta_i_ma": delta, "peak_i_ma": peak, "rms_i_ma": rms, "isat_ma": isat, "required_isat_ma": req, "headroom_ok": isat >= req}

    def fn_check_cbits(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("source") is None:
            return u.need(tid, ["source"])
        text = d.get("source")
        if type(text) is not str or not text.strip() or len(text) > 1000 or any((ord(c) < 32 and c not in "\n\r\t") or ord(c) == 127 for c in text):
            return u.inv(tid, "bad_input")
        wire = d.get("wire_protocol", False)
        if isinstance(wire, str):
            wire = u.csv_bool(wire)
        elif not isinstance(wire, bool):
            wire = None
        if wire is None:
            return u.inv(tid, "bad_input")
        import re
        rx = re.compile(r'\b(unsigned\s+int|signed\s+int|unsigned\s+char|signed\s+char|unsigned\s+short|signed\s+short|unsigned\s+long|signed\s+long|unsigned|signed|int|char|short|long|uint8_t|int8_t|uint16_t|int16_t|uint32_t|int32_t|uint64_t|int64_t)\s+([A-Za-z_]\w*)\s*:\s*(\d+)\s*;')
        out = []
        cnt = 0
        pos = 0
        for no, ln in enumerate(text.splitlines(), 1):
            for mt in rx.finditer(ln):
                t = " ".join(mt.group(1).split())
                fld = mt.group(2)
                w = int(mt.group(3))
                if w < 1 or w > 128:
                    return u.inv(tid, "bad_input")
                cnt += 1
                if not (t.startswith("unsigned") or t.startswith("uint")):
                    out.append({"line": no, "field": fld, "rule": "signed_bitfield", "bits": w})
                if w > 8 or ((pos % 8) + w > 8):
                    out.append({"line": no, "field": fld, "rule": "storage_straddle", "bits": w})
                if wire:
                    out.append({"line": no, "field": fld, "rule": "wire_mask_required", "bits": w})
                pos += w
        out.sort(key=lambda z: (z["line"], z["rule"], z["field"]))
        return {"task_id": tid, "status": "valid", "bitfield_count": cnt, "findings": out,
                "signed_count": sum(1 for z in out if z["rule"] == "signed_bitfield"),
                "straddle_count": sum(1 for z in out if z["rule"] == "storage_straddle"),
                "wire_count": sum(1 for z in out if z["rule"] == "wire_mask_required")}

    CHECK_FNS = {
        "sw-fw-bom-consolidation-attrition": fn_check_bom,
        "sw-fw-boot-fault-injection-vecs": fn_check_ota,
        "sw-fw-brownout-flash-voltage-qa": fn_check_bor,
        "sw-fw-buck-inductor-ripple-calc": fn_check_buck,
        "sw-fw-c-bitfield-portability-lint": fn_check_cbits,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "BLE service & characteristic spec to valid 16/128-bit UUID GATT JSON": "ble-gatt-profile-lint",
  "CAN-bus DBC message/signal definitions to bit-overlap & bounds audit": "can-dbc-bitpack-audit",
  "Board I2C sensor list + ADDR straps to collision-free 7-bit address map": "i2c-bus-address-audit",
  "Sleep uA, active mA, duty cycle & battery mAh to exact field-life days": "iot-battery-life-budget",
  "arm-none-eabi-size / .map summary + MCU limits to Flash/RAM headroom JSON": "linker-flash-ram-budget",
  "STM32/ESP32/RP2040 peripheral spec to zero-collision GPIO pinmux JSON": "mcu-pinmux-conflict-check",
  "Modbus RTU/TCP holding-register CSV to address-overlap & CRC-16 check": "modbus-register-map-lint",
  "Trace amps, copper oz (1/2 oz) & temp rise C to IPC-2221 trace width": "pcb-trace-width-ipc2221",
  "MCU clock Hz + target PWM freq/resolution to exact PSC & ARR registers": "pwm-timer-prescaler-calc",
  "Motor step angle, microstepping, pulley teeth/leadscrew to steps/mm JSON": "stepper-steps-per-mm",
  "Sensor bandwidth Hz, ADC sample rate & impedance to RC filter & DMA math": "sw-fw-adc-antialias-rc-calc",
  "Cellular/BLE AT-command grammar to URC interleave & overflow test suite": "sw-fw-at-modem-parser-vectors",
  "Building-automation BACnet/DNP3 point-list CSV to object-ID & scale QA": "sw-fw-bacnet-dnp3-point-lint",
  "BLE advertising interval ms, TX dBm & payload bytes to uA & scan lag": "sw-fw-ble-adv-interval-power-calc",
  "Li-Ion/LiFePO4 cell specs + series count + shunt mOhm to BMS LUT JSON": "sw-fw-bms-cell-cutoff-lut",
  "KiCad/Altium raw BOM CSV + build qty to consolidated MPN order sheet": "sw-fw-bom-consolidation-attrition",
  "Firmware binary image + header spec to corrupted-OTA test vector pack": "sw-fw-boot-fault-injection-vecs",
  "MCU BOR threshold option bytes + Flash V_prog_min to brownout proof": "sw-fw-brownout-flash-voltage-qa",
  "Buck V_in, V_out, I_load, f_sw & L_uH to ripple current & Isat margin": "sw-fw-buck-inductor-ripple-calc",
  "Embedded C struct bitfields (int a:3;) to endianness & ABI hazard audit": "sw-fw-c-bitfield-portability-lint"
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
