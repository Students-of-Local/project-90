#!/usr/bin/env python3
"""Deterministic renderer for serial-dilution-cfu-calc."""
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

    def fn_render_cf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["colonies_n"], 0, 1000)
        df = u.int_in(d["dil_factor"], 1, 1000000)
        pu = u.int_in(d["plated_ul"], 10, 1000)
        if None in (cn, df, pu):
            return u.inv(tid, "bad_input")
        cfu_ml = u.div_he(cn * df * 1000, pu)
        return {
            "task_id": tid,
            "status": "valid",
            "cfu_per_ml": cfu_ml,
            "countable_plate": 30 <= cn <= 300,
        }

    def fn_render_wb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["conc_ug_ml"], 100, 100000)
        tu = u.int_in(d["target_ug"], 1, 200)
        tl = u.int_in(d["total_ul"], 10, 100)
        if None in (cm, tu, tl):
            return u.inv(tid, "bad_input")
        # sample_ul = target_ug * 1000 / conc_ug_ml
        samp_ul = u.div_he(tu * 1000, cm)
        buf_ul = tl // 4
        water_ul = tl - samp_ul - buf_ul
        return {
            "task_id": tid,
            "status": "valid",
            "sample_ul": samp_ul,
            "buffer_4x_ul": buf_ul,
            "water_ul": water_ul,
            "fits_well": water_ul >= 0,
        }

    def fn_render_wg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["wg_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in s.split(";") if r.strip()]
        if len(rows) < 2:
            return u.inv(tid, "bad_input")
        def _parse_cidr(cstr):
            if "/" not in cstr:
                return None
            ip_s, p_s = cstr.split("/", 1)
            octs = ip_s.split(".")
            if len(octs) != 4:
                return None
            for oc in octs:
                if u.csv_int(oc, 0, 255) is None:
                    return None
            pref = u.csv_int(p_s, 0, 32)
            if pref is None:
                return None
            return ip_s, pref
        iface_cnt = 0
        seen_peers = set()
        peer_ips = {}
        fails = set()
        flagged = set()
        for row in rows:
            cols = [c.strip() for c in row.split("|")]
            if cols[0] == "iface":
                if len(cols) != 3 or iface_cnt > 0:
                    return u.inv(tid, "bad_input")
                iface_cnt += 1
                if not cols[1].startswith("port=") or not cols[2].startswith("cidr="):
                    return u.inv(tid, "bad_input")
                if u.csv_int(cols[1][5:].strip(), 1, 65535) is None or _parse_cidr(cols[2][5:].strip()) is None:
                    return u.inv(tid, "bad_input")
            elif cols[0] == "peer":
                if len(cols) != 5:
                    return u.inv(tid, "bad_input")
                pname = cols[1]
                if not pname or pname in seen_peers or any(c.isspace() for c in pname):
                    return u.inv(tid, "bad_input")
                if not cols[2].startswith("allowed=") or not cols[3].startswith("keepalive=") or not cols[4].startswith("psk="):
                    return u.inv(tid, "bad_input")
                cinfo = _parse_cidr(cols[2][8:].strip())
                ka = u.csv_int(cols[3][10:].strip(), 0, 300)
                psk = u.csv_bool(cols[4][4:].strip())
                if cinfo is None or ka is None or psk is None:
                    return u.inv(tid, "bad_input")
                seen_peers.add(pname)
                pip, ppref = cinfo
                if ppref != 32:
                    fails.add("non_host_peer")
                    flagged.add(pname)
                if ka < 15 or ka > 30:
                    fails.add("bad_keepalive")
                    flagged.add(pname)
                if not psk:
                    fails.add("missing_psk")
                    flagged.add(pname)
                if pip in peer_ips:
                    fails.add("dup_peer_ip")
                    flagged.add(pname)
                    flagged.add(peer_ips[pip])
                else:
                    peer_ips[pip] = pname
            else:
                return u.inv(tid, "bad_input")
        if iface_cnt != 1 or not seen_peers:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "peer_count": len(seen_peers),
            "failed_checks": sorted(fails),
            "flagged_peers": sorted(flagged),
            "wg_hardened": len(fails) == 0,
        }

    def fn_render_wl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["leds_n"], 1, 10000)
        ml = u.int_in(d["ma_per_led"], 10, 100)
        pa = u.int_in(d["psu_amps"], 1, 200)
        if None in (ln, ml, pa):
            return u.inv(tid, "bad_input")
        tot_ma = ln * ml
        req_a_x10 = u.div_he(tot_ma, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "peak_ma": tot_ma,
            "req_amps_x10": req_a_x10,
            "psu_safe": tot_ma <= pa * 800,
        }

    def fn_render_zf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rg = u.int_in(d["ram_gb"], 8, 2048)
        vg = u.int_in(d["vm_res_gb"], 0, 2000)
        ag = u.int_in(d["arc_cap_gb"], 1, 1024)
        if None in (rg, vg, ag) or vg >= rg:
            return u.inv(tid, "bad_input")
        free_gb = rg - vg
        rec_gb = max(2, free_gb // 2)
        return {
            "task_id": tid,
            "status": "valid",
            "host_avail_gb": free_gb,
            "rec_arc_gb": rec_gb,
            "cap_safe": ag <= rec_gb,
        }

    RENDER_FNS = {
        "serial-dilution-cfu-calc": fn_render_cf,
        "western-blot-gel-load": fn_render_wb,
        "sec-wireguard-roadwarrior": fn_render_wg,
        "sec-wled-led-amp-budget": fn_render_wl,
        "sec-zfs-arc-memory-cap": fn_render_zf,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "zb_lq": "sec-zigbee-lqi-route-audit",
        "z2m_c": "sec-zigbee2mqtt-config-lint",
        "zw_nd": "sec-zwave-js-node-health",
        "sh_dc": "selfhost-compose-audit",
        "to_en": "smart-energy-schedule",
    }

    def fn_render_zb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["routers_n"], 1, 200)
        wl = u.int_in(d["weak_links"], 0, 1000)
        ml = u.int_in(d["min_lqi"], 0, 255)
        if None in (rn, wl, ml):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "spof_risk": rn < 2,
            "mesh_strong": rn >= 2 and wl == 0 and ml >= 100,
        }

    def fn_render_z2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["z2m_conf"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in [p.strip() for p in s.split(";") if p.strip()]:
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            k, v = seg.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"channel", "pan_id", "network_key", "permit_join", "frontend_auth"}:
            return u.inv(tid, "bad_input")
        ch = u.csv_int(kv["channel"], 11, 26)
        pj = u.csv_bool(kv["permit_join"])
        fa = u.csv_bool(kv["frontend_auth"])
        pan = kv["pan_id"]
        nk = kv["network_key"]
        hexch = set("0123456789abcdefABCDEF")
        if None in (ch, pj, fa):
            return u.inv(tid, "bad_input")
        if len(pan) != 6 or not pan.lower().startswith("0x") or not all(c in hexch for c in pan[2:]):
            return u.inv(tid, "bad_input")
        if nk != "GENERATE" and (len(nk) != 32 or not all(c in hexch for c in nk)):
            return u.inv(tid, "bad_input")
        fails = []
        qch = ch in (15, 20, 25)
        if not qch:
            fails.append("wifi_overlap_channel")
        if pan.lower() == "0x1a62":
            fails.append("default_pan_id")
        if nk.lower() in ("01030507090b0d0f00020406080a0c0d", "00000000000000000000000000000000"):
            fails.append("default_network_key")
        if pj:
            fails.append("permit_join_enabled")
        if not fa:
            fails.append("frontend_no_auth")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "quiet_channel": qch,
            "failed_checks": fails,
            "cfg_secure": len(fails) == 0,
        }

    def fn_render_zw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nn = u.int_in(d["nodes_n"], 1, 232)
        dn = u.int_in(d["dead_nodes"], 0, 232)
        s2 = u.int_in(d["s2_nodes"], 0, 232)
        if None in (nn, dn, s2) or dn > nn or s2 > nn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "alive_nodes": nn - dn,
            "s2_bps": u.div_he(s2 * 10000, nn),
            "zwave_healthy": dn == 0,
        }

    def fn_render_sh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["compose_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in s.split(";") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        seen_svc = set()
        port_counts = {}
        vol_counts = {}
        unpinned = []
        for row in rows:
            cols = [c.strip() for c in row.split("|")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            svc, img, ports_s, vols_s = cols
            if not svc or svc in seen_svc or not all(ch.isalnum() or ch in "_-" for ch in svc):
                return u.inv(tid, "bad_input")
            if not img or any(c.isspace() for c in img):
                return u.inv(tid, "bad_input")
            seen_svc.add(svc)
            if ":" not in img or img.endswith(":latest") or img.endswith(":"):
                unpinned.append(svc)
            if ports_s != "-":
                p_seen = set()
                for pt_s in [x.strip() for x in ports_s.split(",") if x.strip()]:
                    pv = u.csv_int(pt_s, 1, 65535)
                    if pv is None or pv in p_seen:
                        return u.inv(tid, "bad_input")
                    p_seen.add(pv)
                    port_counts[pv] = port_counts.get(pv, 0) + 1
                if not p_seen:
                    return u.inv(tid, "bad_input")
            if vols_s != "-":
                v_seen = set()
                for vp in [x.strip() for x in vols_s.split(",") if x.strip()]:
                    if not vp.startswith("/") or any(c.isspace() for c in vp) or vp in v_seen:
                        return u.inv(tid, "bad_input")
                    v_seen.add(vp)
                    vol_counts[vp] = vol_counts.get(vp, 0) + 1
                if not v_seen:
                    return u.inv(tid, "bad_input")
        p_dups = sorted(p for p, cnt in port_counts.items() if cnt >= 2)
        s_vols = sorted(v for v, cnt in vol_counts.items() if cnt >= 2)
        unpinned.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "service_count": len(seen_svc),
            "port_collisions": p_dups,
            "unpinned_services": unpinned,
            "shared_volumes": s_vols,
            "compose_ready": len(p_dups) == 0 and len(unpinned) == 0,
        }

    def fn_render_en(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lw = u.int_in(d["load_wh"], 100, 1000000)
        pk = u.int_in(d["peak_c_kwh"], 1, 200)
        op = u.int_in(d["offpk_c_kwh"], 1, 200)
        if None in (lw, pk, op):
            return u.inv(tid, "bad_input")
        pk_c = u.div_he(lw * pk, 1000)
        op_c = u.div_he(lw * op, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "peak_cost_c": pk_c,
            "offpk_cost_c": op_c,
            "savings_c": pk_c - op_c,
        }

    RENDER_FNS = {
        "sec-zigbee-lqi-route-audit": fn_render_zb,
        "sec-zigbee2mqtt-config-lint": fn_render_z2,
        "sec-zwave-js-node-health": fn_render_zw,
        "selfhost-compose-audit": fn_render_sh,
        "smart-energy-schedule": fn_render_en,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "sol_s": "solar-panel-string-sizing",
        "sol_p": "solar-payback-net-meter",
        "ups_p": "ups-power-log-rollup",
        "occ_c": "onet-3356-prepare-occupational-classifications-job-descripti",
        "org_f": "onet-3358-prepare-reports-organization-flow-charts",
    }

    def fn_render_ss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["panels_n"], 1, 40)
        vc = u.int_in(d["voc_cold_x10"], 200, 1000)
        im = u.int_in(d["inv_max_v"], 100, 1500)
        if None in (pn, vc, im):
            return u.inv(tid, "bad_input")
        str_v_x10 = pn * vc
        return {
            "task_id": tid,
            "status": "valid",
            "string_voc_x10": str_v_x10,
            "max_panels": (im * 10) // vc,
            "string_safe": str_v_x10 <= im * 10,
        }

    def fn_render_sp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["quote_usd"], 1000, 500000)
        sv = u.int_in(d["annual_sav_usd"], 100, 100000)
        cp = u.int_in(d["credit_pct"], 0, 50)
        if None in (qt, sv, cp):
            return u.inv(tid, "bad_input")
        net_cost = u.div_he(qt * (100 - cp), 100)
        pb_x10 = u.div_he(net_cost * 10, sv)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cost_usd": net_cost,
            "payback_yr_x10": pb_x10,
            "under_10yr": pb_x10 <= 100,
        }

    def fn_render_up(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["log_lines"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in s.split(";") if x.strip()]
        if not (1 <= len(recs) <= 40):
            return u.inv(tid, "bad_input")
        valid_ev = {"ONBATT", "ONLINE", "LOWBATT", "REPLBATT", "COMMOK", "COMMLOST"}
        prev_ts = -1
        onbatt_ts = None
        outages = 0
        tot_s = 0
        max_s = 0
        lowbatt_n = 0
        replbatt = False
        min_chg = None
        for rec in recs:
            parts = [p.strip() for p in rec.split("|")]
            if len(parts) < 2:
                return u.inv(tid, "bad_input")
            ts_s, ev = parts[0], parts[1]
            if ev not in valid_ev or len(ts_s) != 19 or ts_s[10] != "T" or ts_s[13] != ":" or ts_s[16] != ":":
                return u.inv(tid, "bad_input")
            dt = u.parse_date(ts_s[:10])
            hh_s, mm_s, ss_s = ts_s[11:13], ts_s[14:16], ts_s[17:19]
            if dt is None or not (u.digits(hh_s) and u.digits(mm_s) and u.digits(ss_s)):
                return u.inv(tid, "bad_input")
            hh, mm, ss = int(hh_s), int(mm_s), int(ss_s)
            if not (0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59):
                return u.inv(tid, "bad_input")
            cur_ts = dt.toordinal() * 86400 + hh * 3600 + mm * 60 + ss
            if cur_ts < prev_ts:
                return u.inv(tid, "bad_order")
            prev_ts = cur_ts
            for kv in parts[2:]:
                if "=" not in kv:
                    return u.inv(tid, "bad_input")
                k, v = kv.split("=", 1)
                k, v = k.strip(), v.strip()
                if k == "charge":
                    if not u.digits(v) or int(v) > 100:
                        return u.inv(tid, "bad_input")
                    cv = int(v)
                    min_chg = cv if min_chg is None or cv < min_chg else min_chg
                elif k == "runtime_s":
                    if not u.digits(v) or int(v) > 86400:
                        return u.inv(tid, "bad_input")
                else:
                    return u.inv(tid, "bad_input")
            if ev == "ONBATT":
                if onbatt_ts is None:
                    onbatt_ts = cur_ts
            elif ev == "ONLINE":
                if onbatt_ts is not None:
                    dur = cur_ts - onbatt_ts
                    outages += 1
                    tot_s += dur
                    if dur > max_s:
                        max_s = dur
                    onbatt_ts = None
            elif ev == "LOWBATT":
                lowbatt_n += 1
            elif ev == "REPLBATT":
                replbatt = True
        chg_val = 100 if min_chg is None else min_chg
        res = {
            "task_id": tid,
            "status": "valid",
            "events_n": len(recs),
            "outages_n": outages,
            "tot_out_s": tot_s,
            "max_out_s": max_s,
            "min_charge_pct": chg_val,
            "lowbatt_n": lowbatt_n,
            "replbatt": replbatt,
            "open_outage": onbatt_ts is not None,
            "batt_healthy": (chg_val >= 80) and (not replbatt) and (lowbatt_n == 0),
        }
        return res

    def fn_render_oc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["roles_n"], 1, 5000)
        lo = u.int_in(d["band_lo_usd"], 20000, 500000)
        hi = u.int_in(d["band_hi_usd"], 20000, 1000000)
        if None in (rn, lo, hi) or hi <= lo:
            return u.inv(tid, "bad_input")
        mid = u.div_he(lo + hi, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "band_mid_usd": mid,
            "spread_bps": u.div_he((hi - lo) * 10000, lo),
        }

    def fn_render_og(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hc = u.int_in(d["headcount"], 2, 100000)
        mn = u.int_in(d["managers_n"], 1, 20000)
        ly = u.int_in(d["layers_n"], 1, 20)
        if None in (hc, mn, ly) or mn >= hc:
            return u.inv(tid, "bad_input")
        ic = hc - mn
        span_x10 = u.div_he(ic * 10, mn)
        return {
            "task_id": tid,
            "status": "valid",
            "ic_count": ic,
            "span_x10": span_x10,
            "flat_org": ly <= 5 and span_x10 >= 50,
        }

    RENDER_FNS = {
        "solar-panel-string-sizing": fn_render_ss,
        "solar-payback-net-meter": fn_render_sp,
        "ups-power-log-rollup": fn_render_up,
        "onet-3356-prepare-occupational-classifications-job-descripti": fn_render_oc,
        "onet-3358-prepare-reports-organization-flow-charts": fn_render_og,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "org_an": "onet-3364-analyze-organizational-occupational-industrial-dat",
        "trn_ev": "onet-98-monitor-evaluate-record-training-program",
        "slv_vl": "onet-7250-salvage-value-total-loss-vehicle",
        "ins_fr": "onet-7251-prepare-insurance-forms-indicate-repair",
        "pol_rn": "onet-728-perform-administrative-tasks-maintaining-records",
    }

    def fn_render_oa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hc = u.int_in(d["headcount"], 1, 100000)
        ex = u.int_in(d["exits_yr"], 0, 100000)
        hr = u.int_in(d["hires_yr"], 0, 100000)
        if None in (hc, ex, hr) or ex > hc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "attrition_bps": u.div_he(ex * 10000, hc),
            "net_change": hr - ex,
        }

    def fn_render_tr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["enrolled"], 1, 100000)
        ps = u.int_in(d["passed_n"], 0, 100000)
        av = u.int_in(d["avg_score"], 0, 100)
        if None in (en, ps, av) or ps > en:
            return u.inv(tid, "bad_input")
        pb = u.div_he(ps * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pb,
            "effective_prog": pb >= 8000 and av >= 75,
        }

    def fn_render_sv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["acv_usd"], 500, 500000)
        rp = u.int_in(d["repair_usd"], 0, 500000)
        sl = u.int_in(d["salvage_usd"], 0, 500000)
        if None in (ac, rp, sl) or sl > ac:
            return u.inv(tid, "bad_input")
        tot_cost = rp + sl
        return {
            "task_id": tid,
            "status": "valid",
            "net_payout_usd": ac - sl,
            "repair_ratio_bps": u.div_he(rp * 10000, ac),
            "total_loss": tot_cost >= ac,
        }

    def fn_render_ir(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["parts_usd"], 0, 500000)
        lh = u.int_in(d["labor_hr"], 0, 1000)
        rt = u.int_in(d["rate_usd"], 20, 500)
        dd = u.int_in(d["deduct_usd"], 0, 25000)
        if None in (pt, lh, rt, dd):
            return u.inv(tid, "bad_input")
        est = pt + lh * rt
        return {
            "task_id": tid,
            "status": "valid",
            "estimate_usd": est,
            "insurer_pay_usd": max(0, est - dd),
        }

    def fn_render_rn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pd = u.int_in(d["policies_due"], 1, 100000)
        rn = u.int_in(d["renewed_n"], 0, 100000)
        lp = u.int_in(d["lapsed_n"], 0, 100000)
        if None in (pd, rn, lp) or (rn + lp) > pd:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": pd - rn - lp,
            "renew_bps": u.div_he(rn * 10000, pd),
        }

    RENDER_FNS = {
        "onet-3364-analyze-organizational-occupational-industrial-dat": fn_render_oa,
        "onet-98-monitor-evaluate-record-training-program": fn_render_tr,
        "onet-7250-salvage-value-total-loss-vehicle": fn_render_sv,
        "onet-7251-prepare-insurance-forms-indicate-repair": fn_render_ir,
        "onet-728-perform-administrative-tasks-maintaining-records": fn_render_rn,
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
