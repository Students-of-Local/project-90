#!/usr/bin/env python3
"""Clean-room independent verifier for serial-dilution-cfu-calc."""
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
  "onet-3356-prepare-occupational-classifications-job-descripti": "onet-3356-prepare-occupational-classifications-job-descripti",
  "onet-3358-prepare-reports-organization-flow-charts": "onet-3358-prepare-reports-organization-flow-charts",
  "onet-3364-analyze-organizational-occupational-industrial-dat": "onet-3364-analyze-organizational-occupational-industrial-dat",
  "onet-7250-salvage-value-total-loss-vehicle": "onet-7250-salvage-value-total-loss-vehicle",
  "onet-7251-prepare-insurance-forms-indicate-repair": "onet-7251-prepare-insurance-forms-indicate-repair",
  "onet-728-perform-administrative-tasks-maintaining-records": "onet-728-perform-administrative-tasks-maintaining-records",
  "onet-98-monitor-evaluate-record-training-program": "onet-98-monitor-evaluate-record-training-program",
  "sec-wireguard-roadwarrior": "sec-wireguard-roadwarrior",
  "sec-wled-led-amp-budget": "sec-wled-led-amp-budget",
  "sec-zfs-arc-memory-cap": "sec-zfs-arc-memory-cap",
  "sec-zigbee-lqi-route-audit": "sec-zigbee-lqi-route-audit",
  "sec-zigbee2mqtt-config-lint": "sec-zigbee2mqtt-config-lint",
  "sec-zwave-js-node-health": "sec-zwave-js-node-health",
  "selfhost-compose-audit": "selfhost-compose-audit",
  "serial-dilution-cfu-calc": "serial-dilution-cfu-calc",
  "smart-energy-schedule": "smart-energy-schedule",
  "solar-panel-string-sizing": "solar-panel-string-sizing",
  "solar-payback-net-meter": "solar-payback-net-meter",
  "ups-power-log-rollup": "ups-power-log-rollup",
  "western-blot-gel-load": "western-blot-gel-load"
}
REQ_FIELDS = {
  "onet-3356-prepare-occupational-classifications-job-descripti": [
    "roles_n",
    "band_lo_usd",
    "band_hi_usd"
  ],
  "onet-3358-prepare-reports-organization-flow-charts": [
    "headcount",
    "managers_n",
    "layers_n"
  ],
  "onet-3364-analyze-organizational-occupational-industrial-dat": [
    "headcount",
    "exits_yr",
    "hires_yr"
  ],
  "onet-7250-salvage-value-total-loss-vehicle": [
    "acv_usd",
    "repair_usd",
    "salvage_usd"
  ],
  "onet-7251-prepare-insurance-forms-indicate-repair": [
    "parts_usd",
    "labor_hr",
    "rate_usd",
    "deduct_usd"
  ],
  "onet-728-perform-administrative-tasks-maintaining-records": [
    "policies_due",
    "renewed_n",
    "lapsed_n"
  ],
  "onet-98-monitor-evaluate-record-training-program": [
    "enrolled",
    "passed_n",
    "avg_score"
  ],
  "sec-wireguard-roadwarrior": [
    "wg_spec"
  ],
  "sec-wled-led-amp-budget": [
    "leds_n",
    "ma_per_led",
    "psu_amps"
  ],
  "sec-zfs-arc-memory-cap": [
    "ram_gb",
    "vm_res_gb",
    "arc_cap_gb"
  ],
  "sec-zigbee-lqi-route-audit": [
    "routers_n",
    "weak_links",
    "min_lqi"
  ],
  "sec-zigbee2mqtt-config-lint": [
    "z2m_conf"
  ],
  "sec-zwave-js-node-health": [
    "nodes_n",
    "dead_nodes",
    "s2_nodes"
  ],
  "selfhost-compose-audit": [
    "compose_spec"
  ],
  "serial-dilution-cfu-calc": [
    "colonies_n",
    "dil_factor",
    "plated_ul"
  ],
  "smart-energy-schedule": [
    "load_wh",
    "peak_c_kwh",
    "offpk_c_kwh"
  ],
  "solar-panel-string-sizing": [
    "panels_n",
    "voc_cold_x10",
    "inv_max_v"
  ],
  "solar-payback-net-meter": [
    "quote_usd",
    "annual_sav_usd",
    "credit_pct"
  ],
  "ups-power-log-rollup": [
    "log_lines"
  ],
  "western-blot-gel-load": [
    "conc_ug_ml",
    "target_ug",
    "total_ul"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-3356-prepare-occupational-classifications-job-descripti": [
    "band_hi_usd",
    "band_lo_usd",
    "roles_n"
  ],
  "onet-3358-prepare-reports-organization-flow-charts": [
    "headcount",
    "layers_n",
    "managers_n"
  ],
  "onet-3364-analyze-organizational-occupational-industrial-dat": [
    "exits_yr",
    "headcount",
    "hires_yr"
  ],
  "onet-7250-salvage-value-total-loss-vehicle": [
    "acv_usd",
    "repair_usd",
    "salvage_usd"
  ],
  "onet-7251-prepare-insurance-forms-indicate-repair": [
    "deduct_usd",
    "labor_hr",
    "parts_usd",
    "rate_usd"
  ],
  "onet-728-perform-administrative-tasks-maintaining-records": [
    "lapsed_n",
    "policies_due",
    "renewed_n"
  ],
  "onet-98-monitor-evaluate-record-training-program": [
    "avg_score",
    "enrolled",
    "passed_n"
  ],
  "sec-wireguard-roadwarrior": [
    "wg_spec"
  ],
  "sec-wled-led-amp-budget": [
    "leds_n",
    "ma_per_led",
    "psu_amps"
  ],
  "sec-zfs-arc-memory-cap": [
    "arc_cap_gb",
    "ram_gb",
    "vm_res_gb"
  ],
  "sec-zigbee-lqi-route-audit": [
    "min_lqi",
    "routers_n",
    "weak_links"
  ],
  "sec-zigbee2mqtt-config-lint": [
    "z2m_conf"
  ],
  "sec-zwave-js-node-health": [
    "dead_nodes",
    "nodes_n",
    "s2_nodes"
  ],
  "selfhost-compose-audit": [
    "compose_spec"
  ],
  "serial-dilution-cfu-calc": [
    "colonies_n",
    "dil_factor",
    "plated_ul"
  ],
  "smart-energy-schedule": [
    "load_wh",
    "offpk_c_kwh",
    "peak_c_kwh"
  ],
  "solar-panel-string-sizing": [
    "inv_max_v",
    "panels_n",
    "voc_cold_x10"
  ],
  "solar-payback-net-meter": [
    "annual_sav_usd",
    "credit_pct",
    "quote_usd"
  ],
  "ups-power-log-rollup": [
    "log_lines"
  ],
  "western-blot-gel-load": [
    "conc_ug_ml",
    "target_ug",
    "total_ul"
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
        "cfu_cl": "serial-dilution-cfu-calc",
        "wbl_ld": "western-blot-gel-load",
        "wg_rw": "sec-wireguard-roadwarrior",
        "wled_a": "sec-wled-led-amp-budget",
        "zfs_ar": "sec-zfs-arc-memory-cap",
    }

    def fn_check_cf(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["colonies_n"], 0, 1000)
        f = u.int_in(d["dil_factor"], 1, 1000000)
        p = u.int_in(d["plated_ul"], 10, 1000)
        if any(x is None for x in (c, f, p)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "cfu_per_ml": rhe(c * f * 1000, p),
            "countable_plate": (c >= 30) and (c <= 300),
        }

    def fn_check_wb(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["conc_ug_ml"], 100, 100000)
        t = u.int_in(d["target_ug"], 1, 200)
        v = u.int_in(d["total_ul"], 10, 100)
        if any(x is None for x in (c, t, v)):
            return u.inv(tid, "bad_input")
        sm = rhe(t * 1000, c)
        bf = v // 4
        wt = v - (sm + bf)
        return {
            "task_id": tid,
            "status": "valid",
            "sample_ul": sm,
            "buffer_4x_ul": bf,
            "water_ul": wt,
            "fits_well": wt >= 0,
        }

    def fn_check_wg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = d["wg_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split(";") if x.strip()]
        if len(items) < 2:
            return u.inv(tid, "bad_input")
        def chk_cidr(s):
            if s.count("/") != 1:
                return None
            addr, mask = s.split("/", 1)
            qs = addr.split(".")
            if len(qs) != 4 or any(u.csv_int(q, 0, 255) is None for q in qs):
                return None
            pf = u.csv_int(mask, 0, 32)
            return (addr, pf) if pf is not None else None
        has_if = 0
        names = set()
        ip_owner = {}
        errs = set()
        bad_p = set()
        for it in items:
            parts = [p.strip() for p in it.split("|")]
            if parts[0] == "iface":
                if len(parts) != 3 or has_if >= 1:
                    return u.inv(tid, "bad_input")
                has_if += 1
                if not parts[1].startswith("port=") or not parts[2].startswith("cidr="):
                    return u.inv(tid, "bad_input")
                if u.csv_int(parts[1][5:].strip(), 1, 65535) is None or chk_cidr(parts[2][5:].strip()) is None:
                    return u.inv(tid, "bad_input")
            elif parts[0] == "peer":
                if len(parts) != 5:
                    return u.inv(tid, "bad_input")
                nm = parts[1]
                if not nm or nm in names or (" " in nm) or ("\t" in nm):
                    return u.inv(tid, "bad_input")
                if not parts[2].startswith("allowed=") or not parts[3].startswith("keepalive=") or not parts[4].startswith("psk="):
                    return u.inv(tid, "bad_input")
                ci = chk_cidr(parts[2][8:].strip())
                kv = u.csv_int(parts[3][10:].strip(), 0, 300)
                pk = u.csv_bool(parts[4][4:].strip())
                if ci is None or kv is None or pk is None:
                    return u.inv(tid, "bad_input")
                names.add(nm)
                ip_a, p_len = ci
                if p_len != 32:
                    errs.add("non_host_peer")
                    bad_p.add(nm)
                if not (15 <= kv <= 30):
                    errs.add("bad_keepalive")
                    bad_p.add(nm)
                if not pk:
                    errs.add("missing_psk")
                    bad_p.add(nm)
                if ip_a in ip_owner:
                    errs.add("dup_peer_ip")
                    bad_p.add(nm)
                    bad_p.add(ip_owner[ip_a])
                else:
                    ip_owner[ip_a] = nm
            else:
                return u.inv(tid, "bad_input")
        if has_if != 1 or not names:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "peer_count": len(names),
            "failed_checks": sorted(errs),
            "flagged_peers": sorted(bad_p),
            "wg_hardened": not errs,
        }

    def fn_check_wl(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["leds_n"], 1, 10000)
        m = u.int_in(d["ma_per_led"], 10, 100)
        a = u.int_in(d["psu_amps"], 1, 200)
        if any(x is None for x in (l, m, a)):
            return u.inv(tid, "bad_input")
        ma = l * m
        return {
            "task_id": tid,
            "status": "valid",
            "peak_ma": ma,
            "req_amps_x10": rhe(ma, 100),
            "psu_safe": ma <= 800 * a,
        }

    def fn_check_zf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["ram_gb"], 8, 2048)
        v = u.int_in(d["vm_res_gb"], 0, 2000)
        a = u.int_in(d["arc_cap_gb"], 1, 1024)
        if any(x is None for x in (r, v, a)) or v >= r:
            return u.inv(tid, "bad_input")
        av = r - v
        hlf = av // 2
        rc = hlf if hlf >= 2 else 2
        return {
            "task_id": tid,
            "status": "valid",
            "host_avail_gb": av,
            "rec_arc_gb": rc,
            "cap_safe": a <= rc,
        }

    CHECK_FNS = {
        "serial-dilution-cfu-calc": fn_check_cf,
        "western-blot-gel-load": fn_check_wb,
        "sec-wireguard-roadwarrior": fn_check_wg,
        "sec-wled-led-amp-budget": fn_check_wl,
        "sec-zfs-arc-memory-cap": fn_check_zf,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "zb_lq": "sec-zigbee-lqi-route-audit",
        "z2m_c": "sec-zigbee2mqtt-config-lint",
        "zw_nd": "sec-zwave-js-node-health",
        "sh_dc": "selfhost-compose-audit",
        "to_en": "smart-energy-schedule",
    }

    def fn_check_zb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["routers_n"], 1, 200)
        w = u.int_in(d["weak_links"], 0, 1000)
        l = u.int_in(d["min_lqi"], 0, 255)
        if any(x is None for x in (r, w, l)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "spof_risk": r == 1,
            "mesh_strong": (r >= 2) and (w == 0) and (l >= 100),
        }

    def fn_check_z2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = d["z2m_conf"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        cfg = {}
        for item in [x.strip() for x in txt.split(";") if x.strip()]:
            if "=" not in item:
                return u.inv(tid, "bad_input")
            k, v = item.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        if set(cfg) != {"channel", "pan_id", "network_key", "permit_join", "frontend_auth"}:
            return u.inv(tid, "bad_input")
        chn = u.csv_int(cfg["channel"], 11, 26)
        pjn = u.csv_bool(cfg["permit_join"])
        fau = u.csv_bool(cfg["frontend_auth"])
        pid = cfg["pan_id"]
        key = cfg["network_key"]
        hexd = "0123456789abcdefABCDEF"
        if any(x is None for x in (chn, pjn, fau)):
            return u.inv(tid, "bad_input")
        if len(pid) != 6 or pid[:2].lower() != "0x" or not all(c in hexd for c in pid[2:]):
            return u.inv(tid, "bad_input")
        if key != "GENERATE" and (len(key) != 32 or not all(c in hexd for c in key)):
            return u.inv(tid, "bad_input")
        errs = []
        quiet = chn in (15, 20, 25)
        if not quiet:
            errs.append("wifi_overlap_channel")
        if pid.lower() == "0x1a62":
            errs.append("default_pan_id")
        if key.lower() in ("01030507090b0d0f00020406080a0c0d", "0" * 32):
            errs.append("default_network_key")
        if pjn:
            errs.append("permit_join_enabled")
        if not fau:
            errs.append("frontend_no_auth")
        errs_s = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "quiet_channel": quiet,
            "failed_checks": errs_s,
            "cfg_secure": not errs_s,
        }

    def fn_check_zw(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nodes_n"], 1, 232)
        dd = u.int_in(d["dead_nodes"], 0, 232)
        s = u.int_in(d["s2_nodes"], 0, 232)
        if any(x is None for x in (n, dd, s)) or dd > n or s > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "alive_nodes": n - dd,
            "s2_bps": rhe(s * 10000, n),
            "zwave_healthy": dd == 0,
        }

    def fn_check_sh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = d["compose_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split(";") if x.strip()]
        if not items:
            return u.inv(tid, "bad_input")
        svcs = set()
        p_map = {}
        v_map = {}
        bad_img = []
        for it in items:
            parts = [p.strip() for p in it.split("|")]
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            nm, im, pr, vl = parts
            if not nm or nm in svcs or not all(ch.isalnum() or ch in ("_", "-") for ch in nm):
                return u.inv(tid, "bad_input")
            if not im or (" " in im) or ("\t" in im):
                return u.inv(tid, "bad_input")
            svcs.add(nm)
            if (":" not in im) or im.endswith(":latest") or im.endswith(":"):
                bad_img.append(nm)
            if pr != "-":
                loc_p = set()
                for tok in [x.strip() for x in pr.split(",") if x.strip()]:
                    pn = u.csv_int(tok, 1, 65535)
                    if pn is None or pn in loc_p:
                        return u.inv(tid, "bad_input")
                    loc_p.add(pn)
                    p_map[pn] = p_map.get(pn, 0) + 1
                if not loc_p:
                    return u.inv(tid, "bad_input")
            if vl != "-":
                loc_v = set()
                for path in [x.strip() for x in vl.split(",") if x.strip()]:
                    if (not path.startswith("/")) or (" " in path) or ("\t" in path) or path in loc_v:
                        return u.inv(tid, "bad_input")
                    loc_v.add(path)
                    v_map[path] = v_map.get(path, 0) + 1
                if not loc_v:
                    return u.inv(tid, "bad_input")
        dups = sorted([k for k, v in p_map.items() if v > 1])
        shared = sorted([k for k, v in v_map.items() if v > 1])
        unp = sorted(bad_img)
        return {
            "task_id": tid,
            "status": "valid",
            "service_count": len(svcs),
            "port_collisions": dups,
            "unpinned_services": unp,
            "shared_volumes": shared,
            "compose_ready": (not dups) and (not unp),
        }

    def fn_check_en(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["load_wh"], 100, 1000000)
        p = u.int_in(d["peak_c_kwh"], 1, 200)
        o = u.int_in(d["offpk_c_kwh"], 1, 200)
        if any(x is None for x in (w, p, o)):
            return u.inv(tid, "bad_input")
        cp = rhe(w * p, 1000)
        co = rhe(w * o, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "peak_cost_c": cp,
            "offpk_cost_c": co,
            "savings_c": cp - co,
        }

    CHECK_FNS = {
        "sec-zigbee-lqi-route-audit": fn_check_zb,
        "sec-zigbee2mqtt-config-lint": fn_check_z2,
        "sec-zwave-js-node-health": fn_check_zw,
        "selfhost-compose-audit": fn_check_sh,
        "smart-energy-schedule": fn_check_en,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "sol_s": "solar-panel-string-sizing",
        "sol_p": "solar-payback-net-meter",
        "ups_p": "ups-power-log-rollup",
        "occ_c": "onet-3356-prepare-occupational-classifications-job-descripti",
        "org_f": "onet-3358-prepare-reports-organization-flow-charts",
    }

    def fn_check_ss(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["panels_n"], 1, 40)
        v = u.int_in(d["voc_cold_x10"], 200, 1000)
        m = u.int_in(d["inv_max_v"], 100, 1500)
        if any(x is None for x in (p, v, m)):
            return u.inv(tid, "bad_input")
        sv = p * v
        return {
            "task_id": tid,
            "status": "valid",
            "string_voc_x10": sv,
            "max_panels": (10 * m) // v,
            "string_safe": sv <= 10 * m,
        }

    def fn_check_sp(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["quote_usd"], 1000, 500000)
        s = u.int_in(d["annual_sav_usd"], 100, 100000)
        c = u.int_in(d["credit_pct"], 0, 50)
        if any(x is None for x in (q, s, c)):
            return u.inv(tid, "bad_input")
        nc_usd = rhe(q * (100 - c), 100)
        yr = rhe(nc_usd * 10, s)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cost_usd": nc_usd,
            "payback_yr_x10": yr,
            "under_10yr": yr <= 100,
        }

    def fn_check_up(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["log_lines"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        entries = [seg.strip() for seg in body.split(";") if seg.strip()]
        if len(entries) < 1 or len(entries) > 40:
            return u.inv(tid, "bad_input")
        allowed_events = ("ONBATT", "ONLINE", "LOWBATT", "REPLBATT", "COMMOK", "COMMLOST")
        last_t = None
        start_t = None
        durs = []
        lb = 0
        rb = False
        charges = []
        for ent in entries:
            cols = [c.strip() for c in ent.split("|")]
            if len(cols) < 2:
                return u.inv(tid, "bad_input")
            stamp, kind = cols[0], cols[1]
            if kind not in allowed_events or len(stamp) != 19 or stamp[10] != "T":
                return u.inv(tid, "bad_input")
            day = u.parse_date(stamp[0:10])
            tpart = stamp[11:19].split(":")
            if day is None or len(tpart) != 3 or not all(len(x) == 2 and u.digits(x) for x in tpart):
                return u.inv(tid, "bad_input")
            h, m, sec = int(tpart[0]), int(tpart[1]), int(tpart[2])
            if h > 23 or m > 59 or sec > 59:
                return u.inv(tid, "bad_input")
            epoch_s = day.toordinal() * 86400 + h * 3600 + m * 60 + sec
            if last_t is not None and epoch_s < last_t:
                return u.inv(tid, "bad_order")
            last_t = epoch_s
            for tok in cols[2:]:
                eq = tok.find("=")
                if eq == -1:
                    return u.inv(tid, "bad_input")
                fk, fv = tok[:eq].strip(), tok[eq + 1:].strip()
                if fk == "charge":
                    if not u.digits(fv) or int(fv) > 100:
                        return u.inv(tid, "bad_input")
                    charges.append(int(fv))
                elif fk == "runtime_s":
                    if not u.digits(fv) or int(fv) > 86400:
                        return u.inv(tid, "bad_input")
                else:
                    return u.inv(tid, "bad_input")
            if kind == "ONBATT" and start_t is None:
                start_t = epoch_s
            elif kind == "ONLINE" and start_t is not None:
                durs.append(epoch_s - start_t)
                start_t = None
            elif kind == "LOWBATT":
                lb += 1
            elif kind == "REPLBATT":
                rb = True
        m_chg = min(charges) if charges else 100
        out = {
            "task_id": tid,
            "status": "valid",
            "events_n": len(entries),
            "outages_n": len(durs),
            "tot_out_s": sum(durs),
            "max_out_s": max(durs) if durs else 0,
            "min_charge_pct": m_chg,
            "lowbatt_n": lb,
            "replbatt": rb,
            "open_outage": start_t is not None,
            "batt_healthy": m_chg >= 80 and not rb and lb == 0,
        }
        return out

    def fn_check_oc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["roles_n"], 1, 5000)
        a = u.int_in(d["band_lo_usd"], 20000, 500000)
        b = u.int_in(d["band_hi_usd"], 20000, 1000000)
        if any(x is None for x in (r, a, b)) or b <= a:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "band_mid_usd": rhe(a + b, 2),
            "spread_bps": rhe((b - a) * 10000, a),
        }

    def fn_check_og(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["headcount"], 2, 100000)
        m = u.int_in(d["managers_n"], 1, 20000)
        l = u.int_in(d["layers_n"], 1, 20)
        if any(x is None for x in (h, m, l)) or m >= h:
            return u.inv(tid, "bad_input")
        staff = h - m
        sp = rhe(staff * 10, m)
        return {
            "task_id": tid,
            "status": "valid",
            "ic_count": staff,
            "span_x10": sp,
            "flat_org": (l <= 5) and (sp >= 50),
        }

    CHECK_FNS = {
        "solar-panel-string-sizing": fn_check_ss,
        "solar-payback-net-meter": fn_check_sp,
        "ups-power-log-rollup": fn_check_up,
        "onet-3356-prepare-occupational-classifications-job-descripti": fn_check_oc,
        "onet-3358-prepare-reports-organization-flow-charts": fn_check_og,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "org_an": "onet-3364-analyze-organizational-occupational-industrial-dat",
        "trn_ev": "onet-98-monitor-evaluate-record-training-program",
        "slv_vl": "onet-7250-salvage-value-total-loss-vehicle",
        "ins_fr": "onet-7251-prepare-insurance-forms-indicate-repair",
        "pol_rn": "onet-728-perform-administrative-tasks-maintaining-records",
    }

    def fn_check_oa(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["headcount"], 1, 100000)
        e = u.int_in(d["exits_yr"], 0, 100000)
        hi = u.int_in(d["hires_yr"], 0, 100000)
        if any(x is None for x in (h, e, hi)) or e > h:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "attrition_bps": rhe(e * 10000, h),
            "net_change": hi - e,
        }

    def fn_check_tr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["enrolled"], 1, 100000)
        p = u.int_in(d["passed_n"], 0, 100000)
        a = u.int_in(d["avg_score"], 0, 100)
        if any(x is None for x in (e, p, a)) or p > e:
            return u.inv(tid, "bad_input")
        bps = rhe(p * 10000, e)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": bps,
            "effective_prog": (bps >= 8000) and (a >= 75),
        }

    def fn_check_sv(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["acv_usd"], 500, 500000)
        r = u.int_in(d["repair_usd"], 0, 500000)
        s = u.int_in(d["salvage_usd"], 0, 500000)
        if any(x is None for x in (a, r, s)) or s > a:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "net_payout_usd": a - s,
            "repair_ratio_bps": rhe(r * 10000, a),
            "total_loss": r + s >= a,
        }

    def fn_check_ir(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["parts_usd"], 0, 500000)
        h = u.int_in(d["labor_hr"], 0, 1000)
        r = u.int_in(d["rate_usd"], 20, 500)
        dd = u.int_in(d["deduct_usd"], 0, 25000)
        if any(x is None for x in (p, h, r, dd)):
            return u.inv(tid, "bad_input")
        tot = p + h * r
        pay = tot - dd if tot > dd else 0
        return {
            "task_id": tid,
            "status": "valid",
            "estimate_usd": tot,
            "insurer_pay_usd": pay,
        }

    def fn_check_rn(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["policies_due"], 1, 100000)
        r = u.int_in(d["renewed_n"], 0, 100000)
        l = u.int_in(d["lapsed_n"], 0, 100000)
        if any(x is None for x in (p, r, l)) or r + l > p:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": p - (r + l),
            "renew_bps": rhe(r * 10000, p),
        }

    CHECK_FNS = {
        "onet-3364-analyze-organizational-occupational-industrial-dat": fn_check_oa,
        "onet-98-monitor-evaluate-record-training-program": fn_check_tr,
        "onet-7250-salvage-value-total-loss-vehicle": fn_check_sv,
        "onet-7251-prepare-insurance-forms-indicate-repair": fn_check_ir,
        "onet-728-perform-administrative-tasks-maintaining-records": fn_check_rn,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare occupational classifications, job descriptions, and salary scales": "onet-3356-prepare-occupational-classifications-job-descripti",
  "Prepare reports, such as organization and flow charts and career path reports": "onet-3358-prepare-reports-organization-flow-charts",
  "Analyze organizational, occupational": "onet-3364-analyze-organizational-occupational-industrial-dat",
  "Determine salvage value on total-loss vehicle": "onet-7250-salvage-value-total-loss-vehicle",
  "Prepare insurance forms to indicate repair cost estimates and recommendations": "onet-7251-prepare-insurance-forms-indicate-repair",
  "Perform administrative tasks, such as maintaining records and handling policy renewals": "onet-728-perform-administrative-tasks-maintaining-records",
  "Monitor, evaluate, or record training activities or program effectiveness": "onet-98-monitor-evaluate-record-training-program",
  "WireGuard home server + mobile peers to /32 & keepalive lint": "sec-wireguard-roadwarrior",
  "WLED strip LED count, voltage & mA/LED to PSU Amp & injection": "sec-wled-led-amp-budget",
  "Host RAM GB + hypervisor workload to zfs_arc_max modprobe cap": "sec-zfs-arc-memory-cap",
  "Zigbee mesh link-quality JSON to weak LQI & SPOF router map": "sec-zigbee-lqi-route-audit",
  "Zigbee2MQTT configuration.yaml to channel, pan_id & key audit": "sec-zigbee2mqtt-config-lint",
  "Z-Wave JS node export JSON to dead node, S0-vs-S2 & error card": "sec-zwave-js-node-health",
  "Multi-service homelab Docker Compose to port-collision & volume map": "selfhost-compose-audit",
  "Agar plate colony counts (30-300 TNTC/TFTC) to exact CFU/mL table": "serial-dilution-cfu-calc",
  "Time-of-use tariff table + appliance loads to cheapest kWh run windows": "smart-energy-schedule",
  "Panel Voc/Vmp/temp-coeff + cold-temp C + inverter limits to valid string": "solar-panel-string-sizing",
  "System quote, 30% tax credit, kWh offset & rate to exact payback year": "solar-payback-net-meter",
  "NUT/apcupsd UPS event logs to outage duration & battery-health JSON": "ups-power-log-rollup",
  "BCA protein conc (ug/uL) + target ug/lane to sample/buffer/water uL table": "western-blot-gel-load"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
