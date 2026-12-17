#!/usr/bin/env python3
"""Clean-room independent verifier for sw-fw-fault-log-coredump-parse."""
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
  "sw-fw-fault-log-coredump-parse": "sw-fw-fault-log-coredump-parse",
  "sw-fw-firmware-elf-symbol-diff": "sw-fw-firmware-elf-symbol-diff",
  "sw-fw-firmware-semver-rollback-sec": "sw-fw-firmware-semver-rollback-sec",
  "sw-fw-flash-wear-level-budget": "sw-fw-flash-wear-level-budget",
  "sw-fw-fpga-xdc-pin-bank-audit": "sw-fw-fpga-xdc-pin-bank-audit",
  "sw-fw-freertos-nvic-prio-audit": "sw-fw-freertos-nvic-prio-audit",
  "sw-fw-fsm-unhandled-fault-audit": "sw-fw-fsm-unhandled-fault-audit",
  "sw-fw-gerber-drill-fab-audit": "sw-fw-gerber-drill-fab-audit",
  "sw-fw-gpio-unused-lowpower-audit": "sw-fw-gpio-unused-lowpower-audit",
  "sw-fw-hbridge-deadtime-calc": "sw-fw-hbridge-deadtime-calc",
  "sw-fw-rtc-crystal-load-drift": "sw-fw-rtc-crystal-load-drift",
  "sw-fw-rtos-task-prio-inversion": "sw-fw-rtos-task-prio-inversion",
  "sw-fw-sensor-calibration-poly": "sw-fw-sensor-calibration-poly",
  "sw-fw-spi-bus-timing-budget": "sw-fw-spi-bus-timing-budget",
  "sw-fw-spi-dma-rx-tx-race-check": "sw-fw-spi-dma-rx-tx-race-check",
  "sw-fw-uart-rs485-turnaround-calc": "sw-fw-uart-rs485-turnaround-calc",
  "sw-fw-uds-iso14229-did-matrix": "sw-fw-uds-iso14229-did-matrix",
  "sw-fw-usb-endpoint-fifo-budget": "sw-fw-usb-endpoint-fifo-budget",
  "sw-fw-usb-hid-descriptor-lint": "sw-fw-usb-hid-descriptor-lint",
  "sw-fw-watchdog-tolerance-proof": "sw-fw-watchdog-tolerance-proof"
}
REQ_FIELDS = {
  "sw-fw-fault-log-coredump-parse": [
    "cfsr",
    "hfsr",
    "bfar",
    "mmfar",
    "pc",
    "lr"
  ],
  "sw-fw-firmware-elf-symbol-diff": [
    "base_total",
    "pr_total",
    "modules"
  ],
  "sw-fw-firmware-semver-rollback-sec": [
    "image_counter",
    "otp_counter",
    "hw_id",
    "image_hw_id"
  ],
  "sw-fw-flash-wear-level-budget": [
    "daily_write_bytes",
    "partition_bytes",
    "erase_block_bytes",
    "pe_cycles",
    "warranty_years",
    "wear_factor"
  ],
  "sw-fw-fpga-xdc-pin-bank-audit": [
    "pins_csv"
  ],
  "sw-fw-freertos-nvic-prio-audit": [
    "max_syscall_prio",
    "isr_prio",
    "calls_from_isr",
    "calls_blocking"
  ],
  "sw-fw-fsm-unhandled-fault-audit": [
    "states",
    "events",
    "handled_pairs",
    "silent_fallthrough",
    "logs_fault"
  ],
  "sw-fw-gerber-drill-fab-audit": [
    "layers",
    "units",
    "drill_um",
    "ring_um",
    "min_drill_um",
    "min_ring_um",
    "units_match"
  ],
  "sw-fw-gpio-unused-lowpower-audit": [
    "total",
    "connected",
    "floating_inputs",
    "lowpower_unused"
  ],
  "sw-fw-hbridge-deadtime-calc": [
    "rise",
    "fall",
    "drv",
    "hz",
    "margin"
  ],
  "sw-fw-rtc-crystal-load-drift": [
    "cl_target_pf10",
    "c_stray_pf10",
    "freq_tol_ppm",
    "temp_drift_ppm"
  ],
  "sw-fw-rtos-task-prio-inversion": [
    "tasks",
    "mutexes"
  ],
  "sw-fw-sensor-calibration-poly": [
    "order"
  ],
  "sw-fw-spi-bus-timing-budget": [
    "apb_mhz",
    "devices"
  ],
  "sw-fw-spi-dma-rx-tx-race-check": [
    "code"
  ],
  "sw-fw-uart-rs485-turnaround-calc": [
    "baud",
    "data_bits",
    "stop_bits",
    "parity",
    "rx_delay_ns",
    "termination_ohm",
    "vcc_mv"
  ],
  "sw-fw-uds-iso14229-did-matrix": [
    "rows"
  ],
  "sw-fw-usb-endpoint-fifo-budget": [
    "speed",
    "interfaces",
    "mcu_fifo_bytes",
    "endpoints"
  ],
  "sw-fw-usb-hid-descriptor-lint": [
    "bytes"
  ],
  "sw-fw-watchdog-tolerance-proof": [
    "prescaler",
    "reload",
    "lsi_nom_hz",
    "tol_bp",
    "kick_interval_ms"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-fw-fault-log-coredump-parse": [
    "bfar",
    "cfsr",
    "hfsr",
    "lr",
    "mmfar",
    "pc"
  ],
  "sw-fw-firmware-elf-symbol-diff": [
    "base_total",
    "modules",
    "pr_total"
  ],
  "sw-fw-firmware-semver-rollback-sec": [
    "hw_id",
    "image_counter",
    "image_hw_id",
    "otp_counter"
  ],
  "sw-fw-flash-wear-level-budget": [
    "daily_write_bytes",
    "erase_block_bytes",
    "partition_bytes",
    "pe_cycles",
    "warranty_years",
    "wear_factor"
  ],
  "sw-fw-fpga-xdc-pin-bank-audit": [
    "pins",
    "pins_csv"
  ],
  "sw-fw-freertos-nvic-prio-audit": [
    "calls_blocking",
    "calls_from_isr",
    "isr_prio",
    "max_syscall_prio"
  ],
  "sw-fw-fsm-unhandled-fault-audit": [
    "events",
    "handled_pairs",
    "logs_fault",
    "silent_fallthrough",
    "states"
  ],
  "sw-fw-gerber-drill-fab-audit": [
    "drill_um",
    "layers",
    "min_drill_um",
    "min_ring_um",
    "ring_um",
    "units",
    "units_match"
  ],
  "sw-fw-gpio-unused-lowpower-audit": [
    "connected",
    "floating_inputs",
    "lowpower_unused",
    "total"
  ],
  "sw-fw-hbridge-deadtime-calc": [
    "drv",
    "fall",
    "hz",
    "margin",
    "rise"
  ],
  "sw-fw-rtc-crystal-load-drift": [
    "c_stray_pf10",
    "cl_target_pf10",
    "freq_tol_ppm",
    "temp_drift_ppm"
  ],
  "sw-fw-rtos-task-prio-inversion": [
    "mutexes",
    "tasks"
  ],
  "sw-fw-sensor-calibration-poly": [
    "order",
    "points",
    "points_csv"
  ],
  "sw-fw-spi-bus-timing-budget": [
    "apb_mhz",
    "devices"
  ],
  "sw-fw-spi-dma-rx-tx-race-check": [
    "code"
  ],
  "sw-fw-uart-rs485-turnaround-calc": [
    "baud",
    "data_bits",
    "parity",
    "rx_delay_ns",
    "stop_bits",
    "termination_ohm",
    "vcc_mv"
  ],
  "sw-fw-uds-iso14229-did-matrix": [
    "rows",
    "rows_csv"
  ],
  "sw-fw-usb-endpoint-fifo-budget": [
    "endpoints",
    "interfaces",
    "mcu_fifo_bytes",
    "speed"
  ],
  "sw-fw-usb-hid-descriptor-lint": [
    "bytes"
  ],
  "sw-fw-watchdog-tolerance-proof": [
    "kick_interval_ms",
    "lsi_nom_hz",
    "prescaler",
    "reload",
    "tol_bp"
  ]
}.items()}
CSV_MODES = {
  "sw-fw-fpga-xdc-pin-bank-audit": [
    "pins",
    "pins_csv"
  ],
  "sw-fw-sensor-calibration-poly": [
    "points",
    "points_csv"
  ],
  "sw-fw-uds-iso14229-did-matrix": [
    "rows",
    "rows_csv"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    T1 = "sw-fw-fault-log-coredump-parse"

    T2 = "sw-fw-firmware-elf-symbol-diff"

    T3 = "sw-fw-firmware-semver-rollback-sec"

    T4 = "sw-fw-flash-wear-level-budget"

    T5 = "sw-fw-fpga-xdc-pin-bank-audit"

    def fn_check_fault(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cfsr", "hfsr", "bfar", "mmfar", "pc", "lr")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        out = {}
        for k in req:
            x = u.int_in(d[k], 0, 0xFFFFFFFF)
            if x is None:
                return u.inv(tid, "bad_field")
            out[k] = x
        cfsr = out["cfsr"]
        bits = (0x100, 0x200, 0x10000, 0x2000000, 0x10)
        names = ("IBUSERR", "PRECISERR", "UNDEFINSTR", "DIVBYZERO", "STKOF")
        flags = {}
        any_bit = False
        for name, bit in zip(names, bits):
            b = (cfsr & bit) != 0
            flags[name] = b
            if b:
                any_bit = True
        fault = any_bit or out["hfsr"] != 0
        return {
            "task_id": tid, "status": "valid",
            "cfsr": cfsr, "hfsr": out["hfsr"], "bfar": out["bfar"],
            "mmfar": out["mmfar"], "pc": out["pc"], "lr": out["lr"],
            "flags": flags, "fault": fault,
        }

    def fn_check_elf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("base_total", "pr_total", "modules")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        bt = u.int_in(d["base_total"], 0, 0xFFFFFFFFFFFF)
        pt = u.int_in(d["pr_total"], 0, 0xFFFFFFFFFFFF)
        if bt is None or pt is None:
            return u.inv(tid, "bad_field")
        mods = d["modules"]
        if not isinstance(mods, list) or len(mods) < 1 or len(mods) > 50:
            return u.inv(tid, "bad_field")
        names = []
        table = []
        total_delta = 0
        for row in mods:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_field")
            if not ("m" in row and "b" in row and "p" in row):
                return u.inv(tid, "bad_field")
            nm = u.str_id(row["m"], 80)
            bv = u.int_in(row["b"], 0, 0xFFFFFFFFFFFF)
            pv = u.int_in(row["p"], 0, 0xFFFFFFFFFFFF)
            if nm is None or bv is None or pv is None:
                return u.inv(tid, "bad_field")
            if nm in names:
                return u.inv(tid, "bad_field")
            names.append(nm)
            dv = pv - bv
            total_delta += dv
            table.append({"module": nm, "base": bv, "pr": pv, "delta": dv})
        table.sort(key=lambda x: x["module"])
        growth = pt - bt
        return {
            "task_id": tid, "status": "valid",
            "base_total": bt, "pr_total": pt,
            "growth": growth, "delta_sum": total_delta,
            "tie_out": total_delta == growth, "modules": table,
        }

    def fn_check_ota(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("image_counter", "otp_counter", "hw_id", "image_hw_id")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        image_counter = u.int_in(d["image_counter"], 0, 0xFFFFFFFF)
        otp_counter = u.int_in(d["otp_counter"], 0, 0xFFFFFFFF)
        hw_id = u.str_id(d["hw_id"], 80)
        image_hw_id = u.str_id(d["image_hw_id"], 80)
        if image_counter is None or otp_counter is None or hw_id is None or image_hw_id is None:
            return u.inv(tid, "bad_field")
        hw_match = hw_id == image_hw_id
        counter_ok = image_counter >= otp_counter
        return {
            "task_id": tid, "status": "valid",
            "image_counter": image_counter, "otp_counter": otp_counter,
            "hw_match": hw_match, "counter_ok": counter_ok,
            "counter_delta": image_counter - otp_counter,
            "allowed": hw_match and counter_ok,
        }

    def fn_check_wear(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("daily_write_bytes", "partition_bytes", "erase_block_bytes", "pe_cycles", "warranty_years", "wear_factor")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        daily = u.int_in(d["daily_write_bytes"], 1, 10**12)
        part = u.int_in(d["partition_bytes"], 1, 10**15)
        block = u.int_in(d["erase_block_bytes"], 1, 10**9)
        pe = u.int_in(d["pe_cycles"], 1, 10**9)
        warranty = u.int_in(d["warranty_years"], 1, 100)
        wf = u.int_in(d["wear_factor"], 1, 100)
        if daily is None or part is None or block is None or pe is None or warranty is None or wf is None:
            return u.inv(tid, "bad_field")
        if part % block != 0:
            return u.inv(tid, "bad_field")
        nblocks = part // block
        cycles = nblocks * pe
        de = u.div_he(daily * wf, block)
        if de <= 0:
            return u.inv(tid, "bad_field")
        ye = de * 365
        years = u.div_he(cycles, ye)
        meets = cycles > ye * warranty
        return {
            "task_id": tid, "status": "valid",
            "blocks": nblocks, "total_cycles": cycles,
            "daily_erases": de, "annual_erases": ye,
            "life_years": years, "meets_warranty": meets,
        }

    def fn_check_fpga(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "pins_csv" not in d and "pins" not in d:
            return u.need(tid, ["pins_csv"])
        if "pins_csv" in d:
            csv_text = d["pins_csv"]
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_field")
            rows = u.parse_csv(csv_text, ("sig", "pin", "bank", "std"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_field")
        else:
            pins_val = d["pins"]
            if not isinstance(pins_val, list) or len(pins_val) < 1 or len(pins_val) > 50:
                return u.inv(tid, "bad_field")
            rows = []
            for entry in pins_val:
                if isinstance(entry, dict):
                    if not all(k in entry for k in ("sig", "pin", "bank", "std")):
                        return u.inv(tid, "bad_field")
                    rows.append([entry["sig"], entry["pin"], entry["bank"], entry["std"]])
                elif isinstance(entry, (list, tuple)):
                    if len(entry) != 4:
                        return u.inv(tid, "bad_field")
                    rows.append(list(entry))
                else:
                    return u.inv(tid, "bad_field")
        if len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_field")
        used_pins = set()
        unique_pins = True
        bank_v = {}
        bank_ok = True
        lvds = {}
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_field")
            sig = u.str_id(row[0], 80)
            pin = u.str_id(row[1], 80)
            bank_txt = row[2] if isinstance(row[2], str) else None
            bank_num = u.csv_int(bank_txt, 0, 999) if bank_txt is not None else None
            std = u.str_id(row[3], 80)
            if sig is None or pin is None or bank_num is None or std is None:
                return u.inv(tid, "bad_field")
            volts = {"LVCMOS18": 18, "LVCMOS25": 25, "LVCMOS33": 33, "LVDS_25": 25}
            if std not in volts:
                return u.inv(tid, "bad_field")
            v = volts[std]
            if pin in used_pins:
                unique_pins = False
            else:
                used_pins.add(pin)
            if bank_num in bank_v:
                if bank_v[bank_num] != v:
                    bank_ok = False
            else:
                bank_v[bank_num] = v
            if std == "LVDS_25":
                lvds[sig] = bank_num
        lvds_ok = True
        for sig in lvds:
            if not (sig.endswith("_p") or sig.endswith("_n")):
                lvds_ok = False
                continue
            stem = sig[:-2]
            if stem + "_p" not in lvds or stem + "_n" not in lvds:
                lvds_ok = False
            elif lvds[stem + "_p"] != lvds[stem + "_n"]:
                lvds_ok = False
        banks_out = {str(k): bank_v[k] for k in sorted(bank_v)}
        return {
            "task_id": tid, "status": "valid",
            "unique_pins": unique_pins, "bank_vcc_ok": bank_ok,
            "lvds_pairs_ok": lvds_ok,
            "ok": bool(unique_pins and bank_ok and lvds_ok),
            "signal_count": len(rows), "banks": banks_out,
        }

    CHECK_FNS = {
        T1: fn_check_fault,
        T2: fn_check_elf,
        T3: fn_check_ota,
        T4: fn_check_wear,
        T5: fn_check_fpga,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_nvic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("max_syscall_prio", "isr_prio", "calls_from_isr", "calls_blocking")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        if type(d["calls_from_isr"]) is not bool or type(d["calls_blocking"]) is not bool:
            return u.inv(tid, "bad_value")
        m = u.int_in(d["max_syscall_prio"], 0, 255)
        p = u.int_in(d["isr_prio"], 0, 255)
        if m is None or p is None:
            return u.inv(tid, "bad_value")
        safe = (not d["calls_blocking"]) and ((not d["calls_from_isr"]) or p >= m)
        return {"task_id": tid, "status": "valid", "safe": safe, "margin": p - m}

    def fn_check_fsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("states", "events", "handled_pairs", "silent_fallthrough", "logs_fault")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        if type(d["silent_fallthrough"]) is not bool or type(d["logs_fault"]) is not bool:
            return u.inv(tid, "bad_value")
        s = u.int_in(d["states"], 1, 64)
        e = u.int_in(d["events"], 1, 64)
        hp = u.int_in(d["handled_pairs"], 0, 4096)
        if s is None or e is None or hp is None:
            return u.inv(tid, "bad_value")
        product = s * e
        if hp > product:
            return u.inv(tid, "bad_value")
        complete = (hp == product) and ((not d["silent_fallthrough"]) or d["logs_fault"])
        return {"task_id": tid, "status": "valid", "complete": complete, "missing": product - hp}

    def fn_check_gerber(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("layers", "units", "drill_um", "ring_um", "min_drill_um", "min_ring_um", "units_match")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        if type(d["units_match"]) is not bool:
            return u.inv(tid, "bad_value")
        if not isinstance(d["units"], str) or d["units"] not in ("mm", "in"):
            return u.inv(tid, "bad_value")
        layers = u.int_in(d["layers"], 0, 15)
        drill = u.int_in(d["drill_um"], 50, 10000)
        ring = u.int_in(d["ring_um"], 0, 5000)
        md = u.int_in(d["min_drill_um"], 50, 10000)
        mr = u.int_in(d["min_ring_um"], 0, 5000)
        if layers is None or drill is None or ring is None or md is None or mr is None:
            return u.inv(tid, "bad_value")
        ok = layers == 15 and d["units_match"] and drill >= md and ring >= mr
        return {"task_id": tid, "status": "valid", "pass": ok, "layers_ok": layers == 15}

    def fn_check_gpio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("total", "connected", "floating_inputs", "lowpower_unused")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        total = u.int_in(d["total"], 1, 512)
        conn = u.int_in(d["connected"], 0, 512)
        flt = u.int_in(d["floating_inputs"], 0, 512)
        low = u.int_in(d["lowpower_unused"], 0, 512)
        if total is None or conn is None or flt is None or low is None:
            return u.inv(tid, "bad_value")
        if conn + flt + low != total:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "pass": flt == 0, "bijection": True}

    def fn_check_dtg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("rise", "fall", "drv", "hz", "margin")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        rise = u.int_in(d["rise"], 0, 100000)
        fall = u.int_in(d["fall"], 0, 100000)
        drv = u.int_in(d["drv"], 0, 100000)
        hz = u.int_in(d["hz"], 1000, 200000000)
        mg = u.int_in(d["margin"], 0, 100)
        if rise is None or fall is None or drv is None or hz is None or mg is None:
            return u.inv(tid, "bad_value")
        raw = rise + fall + drv
        req_ns = raw + (raw * mg + 99) // 100
        ticks = (req_ns * hz + 999999999) // 1000000000
        if ticks <= 127:
            reg, ach = ticks, ticks
        elif ticks <= 254:
            ach = ticks + (ticks & 1)
            reg = 0x80 | ((ach // 2) - 64)
        elif ticks <= 504:
            rem = ticks % 8
            ach = ticks + ((8 - rem) if rem else 0)
            reg = 0xA0 | ((ach // 8) - 32)
        elif ticks <= 1008:
            rem = ticks % 16
            ach = ticks + ((16 - rem) if rem else 0)
            reg = 0xC0 | ((ach // 16) - 32)
        elif ticks <= 2016:
            rem = ticks % 32
            ach = ticks + ((32 - rem) if rem else 0)
            reg = 0xE0 | ((ach // 32) - 32)
        else:
            return u.inv(tid, "out_of_range")
        return {"task_id": tid, "status": "valid", "required_ns": req_ns, "ticks": ticks,
                "dtg_reg": reg, "achieved_ticks": ach}

    CHECK_FNS = {
        "sw-fw-freertos-nvic-prio-audit": fn_check_nvic,
        "sw-fw-fsm-unhandled-fault-audit": fn_check_fsm,
        "sw-fw-gerber-drill-fab-audit": fn_check_gerber,
        "sw-fw-gpio-unused-lowpower-audit": fn_check_gpio,
        "sw-fw-hbridge-deadtime-calc": fn_check_dtg,
    }
    return CHECK_FNS


def _init_b2():
    def check_rtc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cl_target_pf10", "c_stray_pf10", "freq_tol_ppm", "temp_drift_ppm")
        miss = []
        for k in req:
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        vt = u.int_in(d.get("cl_target_pf10"), 1, 10000)
        vs = u.int_in(d.get("c_stray_pf10"), 0, 10000)
        vf = u.int_in(d.get("freq_tol_ppm"), 0, 10000)
        vd = u.int_in(d.get("temp_drift_ppm"), 0, 10000)
        if vt is None or vs is None or vf is None or vd is None or vs >= vt:
            return u.inv(tid, "bad_input")
        target = 2 * (vt - vs)
        b = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82)
        best = 0
        bd = None
        m = 1
        for _ in range(5):
            for x in b:
                v = x * m
                dv = abs(v - target)
                if bd is None or dv < bd or (dv == bd and v < best):
                    best = v
                    bd = dv
            m *= 10
        ppm = u.div_he((best - target) * 1000000, 2 * vt)
        secs = u.div_he((vf + vd + abs(ppm)) * (365 * 24 * 3600), 1000000)
        return {"task_id": tid, "status": "valid", "c1_pf10": best, "c2_pf10": best,
                "load_error_ppm": ppm, "drift_sec_yr": secs}

    def check_rtos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if "tasks" not in d:
            miss.append("tasks")
        if "mutexes" not in d:
            miss.append("mutexes")
        if miss:
            return u.need(tid, miss)
        tr = d.get("tasks")
        mr = d.get("mutexes")
        if not isinstance(tr, list) or not isinstance(mr, list):
            return u.inv(tid, "bad_input")
        if len(tr) < 1 or len(tr) > 50 or len(mr) > 50:
            return u.inv(tid, "bad_input")
        pi_map = {}
        for it in mr:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            mid = u.str_id(it.get("id"))
            if mid is None or mid in pi_map or not isinstance(it.get("pi"), bool):
                return u.inv(tid, "bad_input")
            pi_map[mid] = it.get("pi")
        names = set()
        users = {}
        edges = set()
        for it in tr:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            nm = u.str_id(it.get("id"))
            pr = u.int_in(it.get("prio"), 0, 1000)
            lk = it.get("locks")
            if nm is None or nm in names or pr is None or not isinstance(lk, str) or len(lk) > 200:
                return u.inv(tid, "bad_input")
            names.add(nm)
            seq = []
            if lk != "":
                seen = set()
                for p in lk.split(">"):
                    pid = u.str_id(p)
                    if pid is None or pid not in pi_map or pid in seen:
                        return u.inv(tid, "bad_input")
                    seen.add(pid)
                    seq.append(pid)
            for i, m in enumerate(seq):
                if m not in users:
                    users[m] = []
                users[m].append(pr)
                if i + 1 < len(seq):
                    edges.add((m, seq[i + 1]))
        risky = sorted(m for m, ps in users.items()
                       if (not pi_map[m]) and len(ps) >= 2 and max(ps) > min(ps))
        nodes = list(pi_map.keys())
        adj = {n: [] for n in nodes}
        for a, b in edges:
            adj[a].append(b)
        color = {}

        def dfs(n):
            color[n] = 1
            for nx in adj[n]:
                c = color.get(nx, 0)
                if c == 1 or (c == 0 and dfs(nx)):
                    return True
            color[n] = 2
            return False

        cyc = False
        for n in nodes:
            if color.get(n, 0) == 0 and dfs(n):
                cyc = True
                break
        return {"task_id": tid, "status": "valid", "pi_risk": len(risky) > 0,
                "inversion_mutexes": risky, "deadlock_cycle": cyc}

    def check_poly(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if "order" not in d:
            miss.append("order")
        if "points_csv" not in d and "points" not in d:
            miss.append("points_csv")
        if miss:
            return u.need(tid, miss)
        order = u.int_in(d.get("order"), 1, 2)
        if order is None or ("points_csv" in d and "points" in d):
            return u.inv(tid, "bad_input")
        xs = []
        ys = []
        if "points_csv" in d:
            raw = d.get("points_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("raw", "ref"), 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                x = u.csv_int(row[0], 0, 100000)
                y = u.csv_int(row[1], 0, 100000)
                if x is None or y is None:
                    return u.inv(tid, "bad_input")
                xs.append(x)
                ys.append(y)
        else:
            pts = d.get("points")
            if not isinstance(pts, list):
                return u.inv(tid, "bad_input")
            for p in pts:
                if not isinstance(p, dict):
                    return u.inv(tid, "bad_input")
                x = u.int_in(p.get("raw"), 0, 100000)
                y = u.int_in(p.get("ref"), 0, 100000)
                if x is None or y is None:
                    return u.inv(tid, "bad_input")
                xs.append(x)
                ys.append(y)
        n = len(xs)
        if n < 1 or n > 50 or (order == 1 and n < 2) or (order == 2 and n < 3):
            return u.inv(tid, "bad_input")
        Q = 65536
        sx = 0
        sy = 0
        sxx = 0
        sxy = 0
        for x, y in zip(xs, ys):
            sx += x
            sy += y
            sxx += x * x
            sxy += x * y
        if order == 1:
            det = n * sxx - sx * sx
            if det == 0:
                return u.inv(tid, "bad_input")
            a_q = u.div_he((sy * sxx - sx * sxy) * Q, det)
            b_q = u.div_he((n * sxy - sx * sy) * Q, det)
            c_q = 0
        else:
            sxxx = 0
            sxxxx = 0
            sxxy = 0
            for x, y in zip(xs, ys):
                sxxx += x * x * x
                sxxxx += x * x * x * x
                sxxy += x * x * y
            det = (n * (sxx * sxxxx - sxxx * sxxx) - sx * (sx * sxxxx - sxxx * sxx)
                   + sxx * (sx * sxxx - sxx * sxx))
            if det == 0:
                return u.inv(tid, "bad_input")
            an = (sy * (sxx * sxxxx - sxxx * sxxx) - sx * (sxy * sxxxx - sxxx * sxxy)
                  + sxx * (sxy * sxxx - sxx * sxxy))
            bn = (n * (sxy * sxxxx - sxxy * sxxx) - sy * (sx * sxxxx - sxxx * sxx)
                  + sxx * (sx * sxxy - sxy * sxx))
            cn = (n * (sxx * sxxy - sxy * sxxx) - sx * (sx * sxxy - sxy * sxx)
                  + sy * (sx * sxxx - sxx * sxx))
            a_q = u.div_he(an * Q, det)
            b_q = u.div_he(bn * Q, det)
            c_q = u.div_he(cn * Q, det)
        mres = 0
        mpred = 0
        for x, y in zip(xs, ys):
            pred = a_q + b_q * x + c_q * x * x
            mpred = max(mpred, abs(pred))
            mres = max(mres, abs(pred - y * Q))
        lim = 2147483647
        shift = 0
        while shift < 32 and (mpred >> shift) > lim:
            shift += 1
        return {"task_id": tid, "status": "valid", "a_q16": a_q, "b_q16": b_q,
                "c_q16": c_q, "max_residual_q16": mres, "scale_shift": shift,
                "int32_safe": mpred <= lim}

    def check_spi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("apb_mhz", "devices"):
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        apb = u.int_in(d.get("apb_mhz"), 2, 1000)
        devs = d.get("devices")
        if apb is None or not isinstance(devs, list) or len(devs) < 1 or len(devs) > 20:
            return u.inv(tid, "bad_input")
        ids = set()
        recs = []
        for it in devs:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            did = u.str_id(it.get("id"))
            cp = u.int_in(it.get("cpol"), 0, 1)
            ch = u.int_in(it.get("cpha"), 0, 1)
            mh = u.int_in(it.get("max_mhz"), 1, 1000)
            by = u.int_in(it.get("bytes"), 1, 100000)
            rc = it.get("reconfig")
            if did is None or did in ids or cp is None or ch is None or mh is None or by is None or not isinstance(rc, bool):
                return u.inv(tid, "bad_input")
            ids.add(did)
            recs.append((cp, ch, mh, by, rc))
        ok = True
        for i in range(1, len(recs)):
            prev = recs[i - 1]
            cur = recs[i]
            if cur[0] != prev[0] or cur[1] != prev[1]:
                if not cur[4]:
                    ok = False
        slow = min(r[2] for r in recs)
        need = (apb + slow - 1) // slow
        presc = 2
        while presc < need and presc < 1024:
            presc *= 2
        if presc < need:
            return u.inv(tid, "bad_input")
        sck = apb // presc
        if sck < 1:
            return u.inv(tid, "bad_input")
        total = 0
        for r in recs:
            total += u.div_he(r[3] * 8 * presc, apb)
        return {"task_id": tid, "status": "valid", "mode_switch_ok": ok,
                "prescaler": presc, "sck_mhz": sck, "total_us": total}

    def check_dma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "code" not in d:
            return u.need(tid, ["code"])
        code = d.get("code")
        if not isinstance(code, str) or len(code) < 1 or len(code) > 4000:
            return u.inv(tid, "bad_input")
        import re
        low = code.lower()
        markers = ("cs_high", "cs_deassert", "nss_high", "cs_release", "cs_off")
        pos = min((low.find(m) for m in markers if low.find(m) >= 0), default=-1)
        if pos < 0:
            return u.inv(tid, "bad_input")
        pre = low[:pos]
        pat = re.compile(r"(while|wait)[^;{}]{0,80}(bsy|busy|transfer[ _]?complete|waitflag|spi_sr_bsy)")
        waits = pat.search(pre) is not None
        tokens = ("wait_for_dma", "dma_tx_irq", "dma_tx_complete", "txirq", "tx_irq", "tcif", "htif", "dma_tc")
        found = False
        for t in tokens:
            if t in pre:
                found = True
                break
        return {"task_id": tid, "status": "valid", "waits_bsy": waits,
                "uses_dma_tx_irq": found, "cs_safe": bool(waits and not found)}

    CHECK_FNS = {
        "sw-fw-rtc-crystal-load-drift": check_rtc,
        "sw-fw-rtos-task-prio-inversion": check_rtos,
        "sw-fw-sensor-calibration-poly": check_poly,
        "sw-fw-spi-bus-timing-budget": check_spi,
        "sw-fw-spi-dma-rx-tx-race-check": check_dma,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_rs485(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("baud", "data_bits", "stop_bits", "parity", "rx_delay_ns", "termination_ohm", "vcc_mv")
        absent = []
        for k in required:
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        baud = u.int_in(d.get("baud"), 1, 10000000)
        if baud is None:
            return u.inv(tid, "bad_baud")
        db = u.int_in(d.get("data_bits"), 5, 9)
        if db is None:
            return u.inv(tid, "bad_data_bits")
        sb = u.int_in(d.get("stop_bits"), 1, 2)
        if sb is None:
            return u.inv(tid, "bad_stop_bits")
        par = u.str_id(d.get("parity"), 8)
        if par not in ("none", "even", "odd"):
            return u.inv(tid, "bad_parity")
        rx = u.int_in(d.get("rx_delay_ns"), 0, 1000000)
        if rx is None:
            return u.inv(tid, "bad_rx_delay_ns")
        term = u.int_in(d.get("termination_ohm"), 1, 1000000)
        if term is None:
            return u.inv(tid, "bad_termination_ohm")
        vcc = u.int_in(d.get("vcc_mv"), 0, 100000)
        if vcc is None:
            return u.inv(tid, "bad_vcc_mv")
        bits = 1 + db + (0 if par == "none" else 1) + sb
        stop_ns = u.div_he(sb * 1000000000, baud)
        return {
            "task_id": tid,
            "status": "valid",
            "frame_bits": bits,
            "byte_time_us": u.div_he(bits * 1000000, baud),
            "stop_time_ns": stop_ns,
            "slack_ns": stop_ns - rx,
            "term_power_mw": u.div_he(vcc * vcc, term * 1000),
        }

    def fn_check_uds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "rows" in d:
            src = d.get("rows")
            csv_mode = False
        elif "rows_csv" in d:
            src = d.get("rows_csv")
            csv_mode = True
        else:
            return u.need(tid, ["rows"])

        def parse_did(v):
            s = u.str_id(v, 16)
            if s is None:
                return None
            t = s[2:] if s[:2].lower() == "0x" else s
            if len(t) < 1 or len(t) > 4:
                return None
            for c in t:
                if c not in "0123456789abcdefABCDEF":
                    return None
            return int(t, 16)

        def parse_nrc(v):
            if isinstance(v, bool):
                return None
            if isinstance(v, int):
                if v < 0 or v > 255:
                    return None
                return v
            s = u.str_id(v, 8)
            if s is None:
                return None
            t = s
            if t[:2].lower() == "0x":
                t = t[2:]
                if len(t) < 1 or len(t) > 2:
                    return None
                for c in t:
                    if c not in "0123456789abcdefABCDEF":
                        return None
                return int(t, 16)
            if len(t) < 1 or len(t) > 3:
                return None
            for c in t:
                if c not in "0123456789":
                    return None
            val = int(t)
            if val < 0 or val > 255:
                return None
            return val

        nrc_ok = {16, 17, 18, 19, 20, 33, 34, 36, 49, 51, 53, 54, 55, 120, 126, 127}
        sess_ok = ("default", "extended", "programming")
        if csv_mode:
            if not isinstance(src, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(src, ("did", "length", "read_sess", "write_sess", "nrc"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
        else:
            if not isinstance(src, list):
                return u.inv(tid, "bad_rows")
            rows = src
        if len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "no_rows")
        ds = set()
        ns = set()
        wr = 0
        for row in rows:
            if csv_mode:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_row")
                did = parse_did(row[0])
                ln = u.csv_int(row[1], 1, 4095)
                rs = u.str_id(row[2], 16)
                ws = u.str_id(row[3], 16)
                nc = parse_nrc(row[4])
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                for k in ("did", "length", "read_sess", "write_sess", "nrc"):
                    if k not in row:
                        return u.inv(tid, "bad_row")
                did = parse_did(row.get("did"))
                ln = u.int_in(row.get("length"), 1, 4095)
                rs = u.str_id(row.get("read_sess"), 16)
                ws = u.str_id(row.get("write_sess"), 16)
                nc = parse_nrc(row.get("nrc"))
            if did is None or ln is None or nc is None:
                return u.inv(tid, "bad_row")
            if rs not in sess_ok or ws not in sess_ok:
                return u.inv(tid, "bad_session")
            if nc not in nrc_ok:
                return u.inv(tid, "bad_nrc")
            if did in ds:
                return u.inv(tid, "duplicate_did")
            ds.add(did)
            ns.add(nc)
            if ws == "extended":
                wr += 1
        return {"task_id": tid, "status": "valid", "count": len(ds), "dids": sorted("0x%04X" % x for x in ds), "nrcs": sorted(ns), "writable": wr}

    def fn_check_usb_ep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("speed", "interfaces", "mcu_fifo_bytes", "endpoints")
        absent = []
        for k in required:
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        sp = u.str_id(d.get("speed"), 8)
        if sp not in ("full", "high"):
            return u.inv(tid, "bad_speed")
        n_if = u.int_in(d.get("interfaces"), 0, 16)
        if n_if is None:
            return u.inv(tid, "bad_interfaces")
        cap = u.int_in(d.get("mcu_fifo_bytes"), 1, 1048576)
        if cap is None:
            return u.inv(tid, "bad_fifo_cap")
        eps = d.get("endpoints")
        if not isinstance(eps, list) or len(eps) < 1 or len(eps) > 15:
            return u.inv(tid, "bad_endpoints")
        used = set()
        total = 0
        nin = 0
        nout = 0
        for ep in eps:
            if not isinstance(ep, dict):
                return u.inv(tid, "bad_endpoint")
            for k in ("addr", "etype", "max_packet", "fifo_bytes"):
                if k not in ep:
                    return u.inv(tid, "bad_endpoint")
            astr = u.str_id(ep.get("addr"), 8)
            if astr is None:
                return u.inv(tid, "bad_addr")
            t = astr[2:] if astr[:2].lower() == "0x" else astr
            if len(t) < 1 or len(t) > 2:
                return u.inv(tid, "bad_addr")
            for c in t:
                if c not in "0123456789abcdefABCDEF":
                    return u.inv(tid, "bad_addr")
            av = int(t, 16)
            num = av & 0x0F
            if (av & 0x70) != 0 or num == 0:
                return u.inv(tid, "bad_addr")
            incoming = (av & 0x80) != 0
            et = u.str_id(ep.get("etype"), 16)
            if et not in ("bulk", "interrupt", "isochronous", "control"):
                return u.inv(tid, "bad_etype")
            mp = u.int_in(ep.get("max_packet"), 1, 1024)
            if mp is None:
                return u.inv(tid, "bad_max_packet")
            if et == "control":
                if mp > 64:
                    return u.inv(tid, "bad_max_packet")
            elif et == "bulk":
                if sp == "full":
                    if mp not in (8, 16, 32, 64):
                        return u.inv(tid, "bad_max_packet")
                elif mp > 512:
                    return u.inv(tid, "bad_max_packet")
            elif et == "interrupt":
                if sp == "full" and mp > 64:
                    return u.inv(tid, "bad_max_packet")
            else:
                if sp == "full" and mp > 1023:
                    return u.inv(tid, "bad_max_packet")
            fb = u.int_in(ep.get("fifo_bytes"), 0, 1048576)
            if fb is None:
                return u.inv(tid, "bad_fifo_bytes")
            key = (incoming, num)
            if key in used:
                return u.inv(tid, "duplicate_endpoint")
            used.add(key)
            if incoming:
                nin += 1
            else:
                nout += 1
            total += fb
        if total > cap:
            return u.inv(tid, "fifo_over_cap")
        wtotal = 9 + 9 * n_if + 7 * len(eps)
        if wtotal > 65535:
            return u.inv(tid, "wtotal_overflow")
        return {"task_id": tid, "status": "valid", "endpoint_count": len(eps), "in_count": nin, "out_count": nout, "wtotal_length": wtotal, "fifo_total": total}

    def fn_check_hid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "bytes" not in d:
            return u.need(tid, ["bytes"])
        vals = d.get("bytes")
        if not isinstance(vals, list) or len(vals) == 0:
            return u.inv(tid, "bad_bytes")
        bs = []
        for x in vals:
            v = u.int_in(x, 0, 255)
            if v is None:
                return u.inv(tid, "bad_bytes")
            bs.append(v)
        pos = 0
        total = len(bs)
        nitems = 0
        ncoll = 0
        cdepth = 0
        stack = []
        maxpush = 0
        rsize = 0
        rcount = 0
        rid = 0
        bits = {}
        sizes = (0, 1, 2, 4)
        while pos < total:
            b = bs[pos]
            pos += 1
            if b == 0xFE:
                return u.inv(tid, "long_item")
            nbytes = sizes[b & 3]
            itype = (b >> 2) & 3
            itag = (b >> 4) & 15
            if itype == 3:
                return u.inv(tid, "reserved_type")
            if pos + nbytes > total:
                return u.inv(tid, "truncated_item")
            data = 0
            for j in range(nbytes):
                data = data | (bs[pos + j] << (8 * j))
            pos += nbytes
            nitems += 1
            if itype == 1:
                if itag == 7:
                    rsize = data
                elif itag == 8:
                    rid = data
                elif itag == 9:
                    rcount = data
                elif itag == 10:
                    stack.append((rsize, rcount, rid))
                    if len(stack) > maxpush:
                        maxpush = len(stack)
                    if len(stack) > 16:
                        return u.inv(tid, "push_overflow")
                elif itag == 11:
                    if len(stack) == 0:
                        return u.inv(tid, "pop_underflow")
                    rsize, rcount, rid = stack.pop()
            elif itype == 0:
                if itag == 10:
                    ncoll += 1
                    cdepth += 1
                elif itag == 12:
                    if cdepth == 0:
                        return u.inv(tid, "end_without_collection")
                    cdepth -= 1
                elif itag == 8 or itag == 9 or itag == 11:
                    if rid not in bits:
                        bits[rid] = 0
                    bits[rid] = bits[rid] + rsize * rcount
        if len(stack) != 0:
            return u.inv(tid, "unbalanced_push")
        if cdepth != 0:
            return u.inv(tid, "unbalanced_collection")
        for k in bits:
            if bits[k] % 8 != 0:
                return u.inv(tid, "unaligned_report")
        sbits = 0
        for k in bits:
            sbits += bits[k]
        return {"task_id": tid, "status": "valid", "item_count": nitems, "collections": ncoll, "reports": len(bits), "total_bits": sbits, "max_push_depth": maxpush}

    def fn_check_wdt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("prescaler", "reload", "lsi_nom_hz", "tol_bp", "kick_interval_ms")
        absent = []
        for k in required:
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        pres = u.int_in(d.get("prescaler"), 1, 4096)
        if pres is None:
            return u.inv(tid, "bad_prescaler")
        reload = u.int_in(d.get("reload"), 0, 65535)
        if reload is None:
            return u.inv(tid, "bad_reload")
        lsi = u.int_in(d.get("lsi_nom_hz"), 1000, 10000000)
        if lsi is None:
            return u.inv(tid, "bad_lsi")
        tol = u.int_in(d.get("tol_bp"), 0, 5000)
        if tol is None:
            return u.inv(tid, "bad_tol_bp")
        kick = u.int_in(d.get("kick_interval_ms"), 1, 1000000)
        if kick is None:
            return u.inv(tid, "bad_kick")
        ticks = pres * (reload + 1)
        num = ticks * 1000 * 10000
        t_max = u.div_he(num, lsi * (10000 - tol))
        t_min = u.div_he(num, lsi * (10000 + tol))
        if t_min < 2 * kick:
            return u.inv(tid, "insufficient_margin")
        return {"task_id": tid, "status": "valid", "ticks": ticks, "min_ms": t_min, "max_ms": t_max, "margin_ok": True}

    CHECK_FNS = {
        "sw-fw-uart-rs485-turnaround-calc": fn_check_rs485,
        "sw-fw-uds-iso14229-did-matrix": fn_check_uds,
        "sw-fw-usb-endpoint-fifo-budget": fn_check_usb_ep,
        "sw-fw-usb-hid-descriptor-lint": fn_check_hid,
        "sw-fw-watchdog-tolerance-proof": fn_check_wdt,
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
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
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
