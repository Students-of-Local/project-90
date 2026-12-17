#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-hazmat-lq-eq-threshold-qa."""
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
  "mfg-hazmat-lq-eq-threshold-qa": "mfg-hazmat-lq-eq-threshold-qa",
  "mfg-hazmat-warehouse-matrix": "mfg-hazmat-warehouse-matrix",
  "mfg-hos-150-airmile-shorthaul": "mfg-hos-150-airmile-shorthaul",
  "mfg-hos-sleeper-berth-split": "mfg-hos-sleeper-berth-split",
  "mfg-iata-cargo-xml-uld-lint": "mfg-iata-cargo-xml-uld-lint",
  "mfg-shortage-fairshare-alloc": "mfg-shortage-fairshare-alloc",
  "mfg-silver-meal-lotsizing-opt": "mfg-silver-meal-lotsizing-opt",
  "mfg-split-shipment-fc-opt": "mfg-split-shipment-fc-opt",
  "mfg-supplier-moq-tier-compare": "mfg-supplier-moq-tier-compare",
  "mfg-supplier-scar-aging-gate": "mfg-supplier-scar-aging-gate",
  "mfg-telematics-driver-safety": "mfg-telematics-driver-safety",
  "mfg-thermal-shipper-packout": "mfg-thermal-shipper-packout",
  "mfg-tooling-amortization-sunset": "mfg-tooling-amortization-sunset",
  "mfg-trailer-cg-tandem-balance": "mfg-trailer-cg-tandem-balance",
  "mfg-ucp600-letter-credit-check": "mfg-ucp600-letter-credit-check",
  "mfg-uld-contour-fit-verifier": "mfg-uld-contour-fit-verifier",
  "mfg-usmca-rvc-origin-calc": "mfg-usmca-rvc-origin-calc",
  "mfg-vessel-laytime-demurrage": "mfg-vessel-laytime-demurrage",
  "mfg-vmi-consignment-usage-tie": "mfg-vmi-consignment-usage-tie",
  "mfg-wave-pick-cart-clustering": "mfg-wave-pick-cart-clustering"
}
REQ_FIELDS = {
  "mfg-hazmat-lq-eq-threshold-qa": [
    "mode",
    "packing",
    "inner_ml",
    "outer_g"
  ],
  "mfg-hazmat-warehouse-matrix": [
    "class_a",
    "class_b",
    "dist_m",
    "dike",
    "cabinet"
  ],
  "mfg-hos-150-airmile-shorthaul": [
    "la1",
    "lo1",
    "la2",
    "lo2",
    "st",
    "en"
  ],
  "mfg-hos-sleeper-berth-split": [
    "sleeper_min",
    "off_min",
    "duty_min",
    "drive_min"
  ],
  "mfg-iata-cargo-xml-uld-lint": [
    "msg",
    "uld",
    "org",
    "dst",
    "pieces",
    "piece_g",
    "total_g"
  ],
  "mfg-shortage-fairshare-alloc": [
    "supply",
    "tier1_demand",
    "tier2_orders"
  ],
  "mfg-silver-meal-lotsizing-opt": [
    "demands",
    "setup_cost",
    "holding_cost"
  ],
  "mfg-split-shipment-fc-opt": [
    "fc_stock",
    "orders"
  ],
  "mfg-supplier-moq-tier-compare": [
    "demand",
    "suppliers"
  ],
  "mfg-supplier-scar-aging-gate": [
    "as_of",
    "scars"
  ],
  "mfg-telematics-driver-safety": [
    "telemetry"
  ],
  "mfg-thermal-shipper-packout": [
    "ambient_f",
    "setpoint_f",
    "area_sqft",
    "box_r",
    "pcm_kj",
    "transit_hours"
  ],
  "mfg-tooling-amortization-sunset": [
    "capex_cents",
    "adder_cents",
    "receipts"
  ],
  "mfg-trailer-cg-tandem-balance": [
    "tare_lbs",
    "tare_cg_x_in",
    "wheelbase_in",
    "loads"
  ],
  "mfg-ucp600-letter-credit-check": [
    "ship_by",
    "bol_ship_date",
    "presentation_date",
    "expiry_date",
    "lc_currency",
    "invoice_currency",
    "lc_port",
    "bol_port",
    "lc_amount_cents",
    "invoice_amount_cents"
  ],
  "mfg-uld-contour-fit-verifier": [
    "uld",
    "poly",
    "boxes",
    "tare",
    "cap"
  ],
  "mfg-usmca-rvc-origin-calc": [
    "sku",
    "tv",
    "vnm",
    "net",
    "orig",
    "non"
  ],
  "mfg-vessel-laytime-demurrage": [
    "vessel",
    "nor",
    "start",
    "end",
    "shex",
    "rain",
    "allowed",
    "rate"
  ],
  "mfg-vmi-consignment-usage-tie": [
    "sup",
    "start",
    "in",
    "used",
    "end",
    "price",
    "inv_qty",
    "inv"
  ],
  "mfg-wave-pick-cart-clustering": [
    "wave",
    "max_totes",
    "max_wt",
    "orders"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-hazmat-lq-eq-threshold-qa": [
    "inner_ml",
    "mode",
    "outer_g",
    "packing"
  ],
  "mfg-hazmat-warehouse-matrix": [
    "cabinet",
    "class_a",
    "class_b",
    "dike",
    "dist_m"
  ],
  "mfg-hos-150-airmile-shorthaul": [
    "en",
    "la1",
    "la2",
    "lo1",
    "lo2",
    "st"
  ],
  "mfg-hos-sleeper-berth-split": [
    "drive_min",
    "duty_min",
    "off_min",
    "sleeper_min"
  ],
  "mfg-iata-cargo-xml-uld-lint": [
    "dst",
    "msg",
    "org",
    "piece_g",
    "pieces",
    "total_g",
    "uld"
  ],
  "mfg-shortage-fairshare-alloc": [
    "supply",
    "tier1_demand",
    "tier2_orders"
  ],
  "mfg-silver-meal-lotsizing-opt": [
    "demands",
    "holding_cost",
    "setup_cost"
  ],
  "mfg-split-shipment-fc-opt": [
    "fc_stock",
    "orders"
  ],
  "mfg-supplier-moq-tier-compare": [
    "demand",
    "suppliers"
  ],
  "mfg-supplier-scar-aging-gate": [
    "as_of",
    "scars"
  ],
  "mfg-telematics-driver-safety": [
    "telemetry",
    "telemetry_csv"
  ],
  "mfg-thermal-shipper-packout": [
    "ambient_f",
    "area_sqft",
    "box_r",
    "pcm_kj",
    "setpoint_f",
    "transit_hours"
  ],
  "mfg-tooling-amortization-sunset": [
    "adder_cents",
    "capex_cents",
    "receipts"
  ],
  "mfg-trailer-cg-tandem-balance": [
    "loads",
    "tare_cg_x_in",
    "tare_lbs",
    "wheelbase_in"
  ],
  "mfg-ucp600-letter-credit-check": [
    "bol_port",
    "bol_ship_date",
    "expiry_date",
    "invoice_amount_cents",
    "invoice_currency",
    "lc_amount_cents",
    "lc_currency",
    "lc_port",
    "presentation_date",
    "ship_by"
  ],
  "mfg-uld-contour-fit-verifier": [
    "boxes",
    "cap",
    "poly",
    "tare",
    "uld"
  ],
  "mfg-usmca-rvc-origin-calc": [
    "net",
    "non",
    "orig",
    "sku",
    "tv",
    "vnm"
  ],
  "mfg-vessel-laytime-demurrage": [
    "allowed",
    "end",
    "nor",
    "rain",
    "rate",
    "shex",
    "start",
    "vessel"
  ],
  "mfg-vmi-consignment-usage-tie": [
    "end",
    "in",
    "inv",
    "inv_qty",
    "price",
    "start",
    "sup",
    "used"
  ],
  "mfg-wave-pick-cart-clustering": [
    "max_totes",
    "max_wt",
    "orders",
    "wave"
  ]
}.items()}
CSV_MODES = {
  "mfg-telematics-driver-safety": [
    "telemetry",
    "telemetry_csv"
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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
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
    def fn_check_hazmat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        m = d.get("mode")
        p = d.get("packing")
        if type(m) is not str or m not in ("road", "rail", "sea", "air"):
            return u.inv(tid, "bad_mode")
        if type(p) is not str or p not in ("lq", "eq"):
            return u.inv(tid, "bad_pack")
        iv = u.int_in(d.get("inner_ml"), 0, 1000000)
        if iv is None:
            return u.inv(tid, "bad_inner")
        ov = u.int_in(d.get("outer_g"), 0, 100000000)
        if ov is None:
            return u.inv(tid, "bad_outer")
        if p == "eq":
            inner_cap, outer_cap = 30, 1000
        elif m == "air":
            inner_cap, outer_cap = 1000, 30000
        else:
            inner_cap, outer_cap = 5000, 30000
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(iv <= inner_cap and ov <= outer_cap),
            "inner_ok": bool(iv <= inner_cap),
            "outer_ok": bool(ov <= outer_cap),
            "inner_max": inner_cap,
            "outer_max": outer_cap,
        }

    def fn_check_bay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        x = d.get("class_a")
        y = d.get("class_b")
        classes = ("ox", "fl", "co", "wr", "gen")
        if type(x) is not str or x not in classes or type(y) is not str or y not in classes:
            return u.inv(tid, "bad_cls")
        dm = u.int_in(d.get("dist_m"), 0, 100000)
        if dm is None:
            return u.inv(tid, "bad_dist")
        dik = d.get("dike")
        cabv = d.get("cabinet")
        if type(dik) is not str or dik not in ("yes", "no"):
            return u.inv(tid, "bad_flag")
        if type(cabv) is not str or cabv not in ("yes", "no"):
            return u.inv(tid, "bad_flag")
        need = 0
        if x != y and x != "gen" and y != "gen":
            pair = (x, y) if x < y else (y, x)
            table = {
                ("fl", "ox"): 10,
                ("ox", "wr"): 20,
                ("co", "ox"): 5,
                ("fl", "wr"): 15,
                ("co", "fl"): 8,
                ("co", "wr"): 10,
            }
            need = table.get(pair, 0)
        effective = dm + (5 if dik == "yes" else 0)
        ok = need == 0 or effective >= need or (cabv == "yes" and need <= 10)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(ok),
            "required_m": need,
            "effective_m": effective,
        }

    def fn_check_hos150(tid, d, u):
        import math
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        SC = 1000000000
        PI = 3141592653
        a1 = u.int_in(d.get("la1"), -900000, 900000)
        b1 = u.int_in(d.get("lo1"), -1800000, 1800000)
        a2 = u.int_in(d.get("la2"), -900000, 900000)
        b2 = u.int_in(d.get("lo2"), -1800000, 1800000)
        if a1 is None or b1 is None or a2 is None or b2 is None:
            return u.inv(tid, "bad_gps")
        t0 = u.int_in(d.get("st"), 0, 1439)
        if t0 is None:
            return u.inv(tid, "bad_st")
        t1 = u.int_in(d.get("en"), 0, 2879)
        if t1 is None:
            return u.inv(tid, "bad_en")
        if t1 < t0:
            return u.inv(tid, "bad_win")

        def sin_fx(v):
            v2 = v * v // SC
            term = v
            total = v
            term = term * v2 // SC
            total -= term // 6
            term = term * v2 // SC
            total += term // 120
            term = term * v2 // SC
            total -= term // 5040
            term = term * v2 // SC
            total += term // 362880
            term = term * v2 // SC
            total -= term // 39916800
            return total

        p1 = sin_fx((a2 - a1) * PI // 3600000)
        p2 = sin_fx((b2 - b1) * PI // 3600000)
        q1 = sin_fx(PI // 2 - a1 * PI // 1800000)
        q2 = sin_fx(PI // 2 - a2 * PI // 1800000)
        hv = p1 * p1 // SC + ((q1 * q2 // SC) * (p2 * p2 // SC) // SC)
        edge_s = sin_fx(150 * SC // (2 * 3440))
        inside = hv <= edge_s * edge_s // SC
        root = math.isqrt(hv * SC) if hv > 0 else 0
        if root > 700000000:
            nm = 99999
        else:
            r2 = root * root // SC
            term = root
            total = root
            term = term * r2 // SC
            total += term // 6
            term = term * r2 // SC
            total += term * 3 // 40
            term = term * r2 // SC
            total += term * 5 // 112
            term = term * r2 // SC
            total += term * 35 // 1152
            term = term * r2 // SC
            total += term * 63 // 2816
            nm = u.div_he(2 * total * 3440, SC)
        mins = t1 - t0
        dok = mins <= 840
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(inside and dok),
            "within_150nm": bool(inside),
            "duty_ok": bool(dok),
            "distance_nm": nm,
            "duty_min": mins,
        }

    def fn_check_split(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        s = u.int_in(d.get("sleeper_min"), 0, 1440)
        if s is None:
            return u.inv(tid, "bad_slp")
        o = u.int_in(d.get("off_min"), 0, 1440)
        if o is None:
            return u.inv(tid, "bad_off")
        w = u.int_in(d.get("duty_min"), 0, 1440)
        if w is None:
            return u.inv(tid, "bad_duty")
        r = u.int_in(d.get("drive_min"), 0, 1440)
        if r is None:
            return u.inv(tid, "bad_drv")
        ok_pair = s >= 420 and o >= 120 and (s >= 480 or o >= 180)
        pause = s + o if ok_pair else 0
        effective = w - pause if w > pause else 0
        window_left = 840 - effective if effective < 840 else 0
        drive_left = 660 - r if r < 660 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "qualifying": bool(ok_pair),
            "paused_min": pause,
            "remaining_window_min": window_left,
            "remaining_drive_min": drive_left,
            "compliant": bool(ok_pair and effective <= 840 and r <= 660),
        }

    def fn_check_cargo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        mt = d.get("msg")
        if type(mt) is not str or mt not in ("XFWB", "XFFM"):
            return u.inv(tid, "bad_msg")
        ud = d.get("uld")
        allowed = (
            "AKE", "AKH", "ALF", "AMD", "AMJ", "AVA", "AYK", "BUL", "DQB", "DPN",
            "FLA", "HMA", "HMR", "LD3", "LD6", "LD8", "PAG", "PGA", "PMC", "PLA",
            "RAP", "RKN", "SAA", "SAF", "SAP", "SEB", "SIP", "SPG", "TWN", "VZA",
        )
        if type(ud) is not str or ud not in allowed:
            return u.inv(tid, "bad_uld")
        o = d.get("org")
        t = d.get("dst")
        if type(o) is not str or len(o) != 3 or not ("A" <= o[0] <= "Z" and "A" <= o[1] <= "Z" and "A" <= o[2] <= "Z"):
            return u.inv(tid, "bad_air")
        if type(t) is not str or len(t) != 3 or not ("A" <= t[0] <= "Z" and "A" <= t[1] <= "Z" and "A" <= t[2] <= "Z"):
            return u.inv(tid, "bad_air")
        if o == t:
            return u.inv(tid, "same_air")
        n = u.int_in(d.get("pieces"), 1, 100000)
        if n is None:
            return u.inv(tid, "bad_pcs")
        g = u.int_in(d.get("piece_g"), 1, 1000000)
        if g is None:
            return u.inv(tid, "bad_pwt")
        total = u.int_in(d.get("total_g"), 1, 100000000000)
        if total is None:
            return u.inv(tid, "bad_tot")
        want = n * g
        good = total == want
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(good),
            "weight_ok": bool(good),
            "expected_total_g": want,
        }

    CHECK_FNS = {
        "mfg-hazmat-lq-eq-threshold-qa": fn_check_hazmat,
        "mfg-hazmat-warehouse-matrix": fn_check_bay,
        "mfg-hos-150-airmile-shorthaul": fn_check_hos150,
        "mfg-hos-sleeper-berth-split": fn_check_split,
        "mfg-iata-cargo-xml-uld-lint": fn_check_cargo,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_fairshare(tid, d, u):
        F = ("supply", "tier1_demand", "tier2_orders")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in F if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in F for k in d):
            return u.inv(tid, "unknown_field")
        supply = u.int_in(d["supply"], 0, 10 ** 9)
        tier1 = u.int_in(d["tier1_demand"], 0, 10 ** 9)
        if supply is None or tier1 is None:
            return u.inv(tid, "bad_int")
        raw = d["tier2_orders"]
        if not isinstance(raw, list) or len(raw) > 100:
            return u.inv(tid, "bad_tier2_orders")
        orders = []
        for x in raw:
            v = u.int_in(x, 0, 10 ** 9)
            if v is None:
                return u.inv(tid, "bad_tier2_orders")
            orders.append(v)
        t1 = min(supply, tier1)
        rem = supply - t1
        total = sum(orders)
        if total > 0 and rem > 0 and rem < total:
            alloc = [rem * x // total for x in orders]
            left = rem - sum(alloc)
            rank = sorted(range(len(orders)), key=lambda i: (-(rem * orders[i] % total), i))
            for i in rank[:left]:
                alloc[i] += 1
            rem_out = 0
        elif total > 0 and rem > 0:
            alloc = list(orders)
            rem_out = rem - total
        else:
            alloc = [0] * len(orders)
            rem_out = rem
        return {
            "task_id": tid, "status": "valid", "tier1_allocated": t1,
            "tier1_shortfall": tier1 - t1, "tier2_allocations": alloc,
            "unallocated": rem_out,
            "conserved": t1 + sum(alloc) + rem_out == supply,
        }

    def fn_check_lotsizing(tid, d, u):
        F = ("demands", "setup_cost", "holding_cost")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in F if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in F for k in d):
            return u.inv(tid, "unknown_field")
        raw = d["demands"]
        if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 40:
            return u.inv(tid, "bad_demands")
        dem = []
        for x in raw:
            v = u.int_in(x, 0, 100000)
            if v is None:
                return u.inv(tid, "bad_demands")
            dem.append(v)
        S = u.int_in(d["setup_cost"], 0, 1000000)
        H = u.int_in(d["holding_cost"], 0, 1000000)
        if S is None or H is None:
            return u.inv(tid, "bad_cost")
        n = len(dem)
        sm_orders = []
        sm_cost = 0
        pos = 0
        while pos < n:
            if dem[pos] == 0:
                pos += 1
                continue
            bt = None
            bm = 1
            h = 0
            m = 1
            while pos + m <= n:
                if m > 1:
                    h += H * dem[pos + m - 1] * (m - 1)
                tot = S + h
                if bt is None or tot * bm <= bt * m:
                    bt = tot
                    bm = m
                else:
                    break
                m += 1
            sm_orders.append(sum(dem[pos:pos + bm]))
            sm_cost += bt
            pos += bm
        DP = [None] * (n + 1)
        prev = [(0, False)] * (n + 1)
        DP[0] = 0
        for end in range(1, n + 1):
            bc = None
            bp = (0, False)
            for start in range(end):
                qty = sum(dem[start:end])
                if qty == 0:
                    val = DP[start]
                    placed = False
                else:
                    h = 0
                    for k in range(start, end):
                        h += H * dem[k] * (k - start)
                    val = DP[start] + S + h
                    placed = True
                if bc is None or val < bc:
                    bc = val
                    bp = (start, placed)
            DP[end] = bc
            prev[end] = bp
        orders = []
        end = n
        while end > 0:
            start, placed = prev[end]
            if placed:
                orders.append(sum(dem[start:end]))
            end = start
        orders.reverse()
        lfl = sum(S for q in dem if q > 0)
        return {
            "task_id": tid, "status": "valid", "optimal_cost": DP[n],
            "silver_meal_cost": sm_cost, "lot_for_lot_cost": lfl,
            "optimal_orders": orders, "silver_meal_orders": sm_orders,
            "beats_lfl": DP[n] <= lfl, "ww_beats_or_equals_sm": DP[n] <= sm_cost,
        }

    def fn_check_split_fc(tid, d, u):
        F = ("fc_stock", "orders")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in F if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in F for k in d):
            return u.inv(tid, "unknown_field")
        raw_s = d["fc_stock"]
        raw_o = d["orders"]
        if not isinstance(raw_s, list) or len(raw_s) < 1 or len(raw_s) > 5:
            return u.inv(tid, "bad_fc_stock")
        if not isinstance(raw_o, list) or len(raw_o) < 1 or len(raw_o) > 6:
            return u.inv(tid, "bad_orders")
        stock = []
        for x in raw_s:
            v = u.int_in(x, 0, 100000)
            if v is None:
                return u.inv(tid, "bad_fc_stock")
            stock.append(v)
        orders = []
        for x in raw_o:
            v = u.int_in(x, 1, 100000)
            if v is None:
                return u.inv(tid, "bad_orders")
            orders.append(v)
        ts = sum(stock)
        td = sum(orders)
        if ts < td:
            return u.inv(tid, "insufficient_stock")
        n = len(orders)
        m = len(stock)
        pos_fcs = [j for j in range(m) if stock[j] > 0]
        pos_mask = 0
        for j in pos_fcs:
            pos_mask |= 1 << j
        memo = {}

        def fill_component(om, fm):
            osel = [i for i in range(n) if (om >> i) & 1]
            fsel = [j for j in range(m) if (fm >> j) & 1]
            rem_o = [orders[i] for i in osel]
            rem_f = [stock[j] for j in fsel]
            mat = {i: [0] * m for i in osel}
            p_o = 0
            p_f = 0
            edges = 0
            while p_o < len(osel) and p_f < len(fsel):
                amt = min(rem_o[p_o], rem_f[p_f])
                mat[osel[p_o]][fsel[p_f]] += amt
                edges += 1
                rem_o[p_o] -= amt
                rem_f[p_f] -= amt
                if rem_o[p_o] == 0:
                    p_o += 1
                if rem_f[p_f] == 0:
                    p_f += 1
            return edges, tuple((i, tuple(mat[i])) for i in osel)

        def solve(om, avail_f):
            key = (om, avail_f)
            if key in memo:
                return memo[key]
            if om == 0:
                res = (0, ())
                memo[key] = res
                return res
            anchor = 1 << (om.bit_length() - 1)
            best_res = None
            sub_o = om
            while sub_o:
                if sub_o & anchor:
                    need_tot = sum(orders[i] for i in range(n) if (sub_o >> i) & 1)
                    rest_o = om ^ sub_o
                    sub_f = avail_f
                    while sub_f:
                        cap_tot = sum(stock[j] for j in range(m) if (sub_f >> j) & 1)
                        if cap_tot >= need_tot:
                            tail = solve(rest_o, avail_f ^ sub_f)
                            if tail is not None:
                                e_cnt, rows_t = fill_component(sub_o, sub_f)
                                tot_e = e_cnt + tail[0]
                                if best_res is None or tot_e <= best_res[0]:
                                    comb = dict(tail[1])
                                    for r_i, r_v in rows_t:
                                        comb[r_i] = r_v
                                    cand = (tot_e, tuple(sorted(comb.items())))
                                    if best_res is None or cand < best_res:
                                        best_res = cand
                        sub_f = (sub_f - 1) & avail_f
                sub_o = (sub_o - 1) & om
            memo[key] = best_res
            return best_res

        ans = solve((1 << n) - 1, pos_mask)
        if ans is None:
            return u.inv(tid, "infeasible")
        best_ships, row_pairs = ans
        best_grid = [list(r) for _, r in row_pairs]
        return {
            "task_id": tid, "status": "valid", "allocations": best_grid,
            "min_shipments": best_ships, "total_shipments": best_ships,
            "total_stock": ts, "total_demand": td,
            "conserved": all(sum(best_grid[k]) == orders[k] for k in range(n)),
        }

    def fn_check_moq(tid, d, u):
        F = ("demand", "suppliers")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in F if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in F for k in d):
            return u.inv(tid, "unknown_field")
        demand = u.int_in(d["demand"], 1, 500)
        if demand is None:
            return u.inv(tid, "bad_demand")
        raw = d["suppliers"]
        if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 6:
            return u.inv(tid, "bad_suppliers")
        parsed = []
        names = []
        for row in raw:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_supplier")
            for k in row:
                if k not in ("id", "moq", "cap", "tiers"):
                    return u.inv(tid, "bad_supplier")
            for k in ("id", "moq", "cap", "tiers"):
                if k not in row or row[k] is None:
                    return u.inv(tid, "bad_supplier")
            name = u.str_id(row["id"])
            moq = u.int_in(row["moq"], 0, 10 ** 6)
            cap = u.int_in(row["cap"], 0, 10 ** 6)
            if name is None or moq is None or cap is None or cap < moq:
                return u.inv(tid, "bad_supplier")
            tiers_raw = row["tiers"]
            if not isinstance(tiers_raw, list) or not (1 <= len(tiers_raw) <= 10):
                return u.inv(tid, "bad_supplier")
            steps = []
            last = -1
            for pair in tiers_raw:
                if not isinstance(pair, list) or len(pair) != 2:
                    return u.inv(tid, "bad_supplier")
                a = u.int_in(pair[0], 0, 10 ** 6)
                b = u.int_in(pair[1], 1, 10 ** 9)
                if a is None or b is None or a <= last:
                    return u.inv(tid, "bad_supplier")
                last = a
                steps.append((a, b))
            if steps[0][0] > (moq if moq > 1 else 1):
                return u.inv(tid, "bad_supplier")
            names.append(name)
            parsed.append((name, moq, cap, steps))
        if len(set(names)) != len(names):
            return u.inv(tid, "bad_supplier")
        states = {0: (0, ())}
        for name, moq, cap, steps in parsed:
            low = max(moq, 1)
            choice_set = {0}
            if cap >= low:
                if moq > demand:
                    choice_set.add(moq)
                else:
                    choice_set.update(range(low, min(cap, demand) + 1))
                floor_over = max(low, demand + 1)
                for mq, _ in steps:
                    if floor_over <= mq <= cap:
                        choice_set.add(mq)
            choices = sorted(choice_set)
            priced = []
            for q in choices:
                if q == 0:
                    priced.append((0, 0))
                else:
                    price = steps[0][1]
                    for mq, uc in steps:
                        if mq <= q:
                            price = uc
                    priced.append((q, q * price))
            nxt = {}
            for have, (spent, picks) in states.items():
                for qty, add in priced:
                    nh = have + qty
                    if nh > demand:
                        nh = demand
                    ns = spent + add
                    np = picks + (qty,)
                    cur = nxt.get(nh)
                    if cur is None or (ns, np) < cur:
                        nxt[nh] = (ns, np)
            states = nxt
        ans = states.get(demand)
        if ans is None:
            return u.inv(tid, "infeasible")
        spent, picks = ans
        awards = []
        total_qty = 0
        for i, qty in enumerate(picks):
            if qty > 0:
                name, moq, cap, steps = parsed[i]
                price = steps[0][1]
                for mq, uc in steps:
                    if mq <= qty:
                        price = uc
                awards.append([name, qty, qty * price])
                total_qty += qty
        return {
            "task_id": tid, "status": "valid", "total_cost_cents": spent,
            "total_qty": total_qty, "awards": awards,
            "demand_met": total_qty >= demand,
        }

    def fn_check_scar(tid, d, u):
        F = ("as_of", "scars")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in F if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in F for k in d):
            return u.inv(tid, "unknown_field")
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_date")
        raw = d["scars"]
        if not isinstance(raw, list) or len(raw) > 50:
            return u.inv(tid, "bad_scars")
        rows = []
        blocked = []
        open_cnt = 0
        skeleton = ("supplier", "opened", "severity", "containment", "root_cause", "verification")
        for rec in raw:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_scar")
            for k in rec:
                if k not in skeleton:
                    return u.inv(tid, "bad_scar")
            for k in ("supplier", "opened", "severity"):
                if k not in rec or rec[k] is None:
                    return u.inv(tid, "bad_scar")
            supplier = u.str_id(rec["supplier"])
            if supplier is None:
                return u.inv(tid, "bad_scar")
            start = u.parse_date(rec["opened"])
            if start is None:
                return u.inv(tid, "bad_scar_date")
            if start > as_of:
                return u.inv(tid, "opened_after_as_of")
            level = u.str_id(rec["severity"])
            if level not in ("critical", "standard"):
                return u.inv(tid, "bad_severity")
            marks = {"containment": None, "root_cause": None, "verification": None}
            for k in marks:
                val = rec.get(k)
                if val is not None:
                    got = u.parse_date(val)
                    if got is None or got < start or got > as_of:
                        return u.inv(tid, "bad_scar_date")
                    marks[k] = got
            age = (as_of - start).days
            days = {}
            for k in marks:
                days[k] = (marks[k] - start).days if marks[k] is not None else age
            c_over = days["containment"] > 15
            r_over = days["root_cause"] > 30
            v_over = days["verification"] > 60
            is_open = marks["verification"] is None
            if is_open:
                open_cnt += 1
            if level == "critical" and is_open and (c_over or r_over or v_over):
                blocked.append(supplier)
            rows.append({
                "supplier": supplier, "age_days": age,
                "containment_days": days["containment"],
                "root_cause_days": days["root_cause"],
                "verification_days": days["verification"],
                "containment_overdue": c_over, "root_cause_overdue": r_over,
                "verification_overdue": v_over, "open": is_open,
            })
        holds = sorted(set(blocked))
        return {
            "task_id": tid, "status": "valid", "rows": rows,
            "open_scar_count": open_cnt, "payment_hold": bool(holds),
            "payment_hold_suppliers": holds,
        }

    CHECK_FNS = {
        "mfg-shortage-fairshare-alloc": fn_check_fairshare,
        "mfg-silver-meal-lotsizing-opt": fn_check_lotsizing,
        "mfg-split-shipment-fc-opt": fn_check_split_fc,
        "mfg-supplier-moq-tier-compare": fn_check_moq,
        "mfg-supplier-scar-aging-gate": fn_check_scar,
    }
    return CHECK_FNS


def _init_b2():
    def _bad(tid, u):
        return u.inv(tid, "bad_input")

    def check_telematics(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        has_json = "telemetry" in d
        has_csv = "telemetry_csv" in d
        if has_json == has_csv:
            return _bad(tid, u)
        recs = []
        if has_csv:
            table = u.parse_csv(d.get("telemetry_csv"), ("driver_id", "miles", "idle_sec", "speeding", "hard_brakes"), 20)
            if not table:
                return _bad(tid, u)
            for cells in table:
                drv = u.str_id(cells[0], 40)
                mi = u.csv_int(cells[1], 1, 1000000)
                idl = u.csv_int(cells[2], 0, 100000000)
                sp = u.csv_int(cells[3], 0, 100000)
                hb = u.csv_int(cells[4], 0, 100000)
                if None in (drv, mi, idl, sp, hb):
                    return _bad(tid, u)
                recs.append((drv, mi, idl, sp, hb))
        else:
            raw_arr = d.get("telemetry")
            if type(raw_arr) is not list or not (1 <= len(raw_arr) <= 20):
                return _bad(tid, u)
            for item in raw_arr:
                if type(item) is not list or len(item) != 5:
                    return _bad(tid, u)
                drv = u.str_id(item[0], 40)
                mi = u.int_in(item[1], 1, 1000000)
                idl = u.int_in(item[2], 0, 100000000)
                sp = u.int_in(item[3], 0, 100000)
                hb = u.int_in(item[4], 0, 100000)
                if None in (drv, mi, idl, sp, hb):
                    return _bad(tid, u)
                recs.append((drv, mi, idl, sp, hb))
        driver_ids = {rec[0] for rec in recs}
        if len(driver_ids) != len(recs):
            return _bad(tid, u)
        sum_mi = sum(rec[1] for rec in recs)
        if sum_mi <= 0:
            return _bad(tid, u)
        sum_idle = sum(rec[2] for rec in recs)
        sum_sp = sum(rec[3] for rec in recs)
        sum_hb = sum(rec[4] for rec in recs)
        ev_rate = u.div_he((sum_sp + sum_hb) * 1000, sum_mi)
        wt_rate = u.div_he((sum_sp * 2 + sum_hb * 5) * 1000, sum_mi)
        fuel_mg = u.div_he(sum_idle * 500, 3600)
        safety = max(0, 100 - wt_rate)
        return {
            "task_id": tid,
            "status": "valid",
            "drivers": len(recs),
            "total_miles": sum_mi,
            "events_per_1000_miles": ev_rate,
            "weighted_incidents_per_1000_miles": wt_rate,
            "idle_fuel_milligal": fuel_mg,
            "safety_score": safety,
            "mile_tieout": True,
        }

    def check_thermal(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        amb_list = d.get("ambient_f")
        sp_f = u.int_in(d.get("setpoint_f"), 0, 120)
        area_sf = u.int_in(d.get("area_sqft"), 1, 1000000)
        r_val = u.int_in(d.get("box_r"), 1, 10000)
        pcm_kj = u.int_in(d.get("pcm_kj"), 1, 1000000000)
        req_hrs = u.int_in(d.get("transit_hours"), 1, 1000)
        if type(amb_list) is not list or not (1 <= len(amb_list) <= 24):
            return _bad(tid, u)
        if None in (sp_f, area_sf, r_val, pcm_kj, req_hrs):
            return _bad(tid, u)
        parsed_t = []
        for entry in amb_list:
            tv = u.int_in(entry, -40, 140)
            if tv is None:
                return _bad(tid, u)
            parsed_t.append(tv)
        excess_sum = sum(tv - sp_f for tv in parsed_t if tv > sp_f)
        ua_m = u.div_he(area_sf * 1000, r_val)
        gain_m = ua_m * excess_sum
        cap_m = u.div_he(pcm_kj * 1000000, 1055)
        hold_h = u.div_he(cap_m * len(parsed_t), gain_m) if gain_m > 0 else 1000000
        return {
            "task_id": tid,
            "status": "valid",
            "ua_milli_btu_per_hour_f": ua_m,
            "heat_gain_mbtu": gain_m,
            "pcm_capacity_mbtu": cap_m,
            "hold_hours": hold_h,
            "meets_hold": hold_h >= req_hrs,
            "transit_hours": req_hrs,
        }

    def check_tooling(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        capex_c = u.int_in(d.get("capex_cents"), 1, 10 ** 15)
        adder_c = u.int_in(d.get("adder_cents"), 1, 10 ** 12)
        raw_recs = d.get("receipts")
        if capex_c is None or adder_c is None or type(raw_recs) is not list or not (1 <= len(raw_recs) <= 50):
            return _bad(tid, u)
        qtys = []
        for entry in raw_recs:
            if type(entry) is not list or len(entry) != 3:
                return _bad(tid, u)
            po_id = u.str_id(entry[0], 40)
            sku_id = u.str_id(entry[1], 40)
            q_val = u.int_in(entry[2], 1, 10 ** 9)
            if None in (po_id, sku_id, q_val):
                return _bad(tid, u)
            qtys.append(q_val)
        q_pb, r_pb = divmod(capex_c, adder_c)
        pb_units = q_pb + (1 if r_pb else 0)
        running = 0
        hit_line = 0
        for line_no, q_val in enumerate(qtys, 1):
            running += q_val
            if hit_line == 0 and running * adder_c >= capex_c:
                hit_line = line_no
        rec_c = min(capex_c, running * adder_c)
        return {
            "task_id": tid,
            "status": "valid",
            "payback_units": pb_units,
            "total_units": running,
            "recovered_cents": rec_c,
            "unearned_cents": capex_c - rec_c,
            "sunset_reached": hit_line > 0,
            "sunset_line": hit_line,
            "lines": len(qtys),
        }

    def check_trailer(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        tare_w = u.int_in(d.get("tare_lbs"), 1, 30000)
        tare_arm = u.int_in(d.get("tare_cg_x_in"), -200, 500)
        wb_in = u.int_in(d.get("wheelbase_in"), 100, 700)
        cargo = d.get("loads")
        if None in (tare_w, tare_arm, wb_in) or type(cargo) is not list or not (1 <= len(cargo) <= 50):
            return _bad(tid, u)
        pairs = []
        for entry in cargo:
            if type(entry) is not list or len(entry) != 2:
                return _bad(tid, u)
            wt = u.int_in(entry[0], 1, 60000)
            arm = u.int_in(entry[1], -200, 600)
            if wt is None or arm is None:
                return _bad(tid, u)
            pairs.append((wt, arm))
        gross_w = tare_w + sum(wt for wt, _ in pairs)
        net_mom = tare_w * tare_arm + sum(wt * arm for wt, arm in pairs)
        rear_w = u.div_he(net_mom, wb_in)
        front_w = gross_w - rear_w
        legal = (0 <= front_w <= 34000) and (0 <= rear_w <= 34000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_lbs": gross_w,
            "fifth_wheel_lbs": front_w,
            "tandem_lbs": rear_w,
            "within_limit": legal,
            "balanced": True,
        }

    def check_ucp600(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        dt_ship_by = u.parse_date(d.get("ship_by"))
        dt_bol = u.parse_date(d.get("bol_ship_date"))
        dt_pres = u.parse_date(d.get("presentation_date"))
        dt_exp = u.parse_date(d.get("expiry_date"))
        cur_lc = u.str_id(d.get("lc_currency"), 10)
        cur_inv = u.str_id(d.get("invoice_currency"), 10)
        port_lc = u.str_id(d.get("lc_port"), 40)
        port_bol = u.str_id(d.get("bol_port"), 40)
        amt_lc = u.int_in(d.get("lc_amount_cents"), 1, 10 ** 15)
        amt_inv = u.int_in(d.get("invoice_amount_cents"), 1, 10 ** 15)
        if None in (dt_ship_by, dt_bol, dt_pres, dt_exp, cur_lc, cur_inv, port_lc, port_bol, amt_lc, amt_inv):
            return _bad(tid, u)
        pres_days = dt_pres.toordinal() - dt_bol.toordinal()
        discrepancies = {
            "late_shipment": dt_bol > dt_ship_by,
            "late_presentation": pres_days > 21,
            "expired": dt_pres > dt_exp,
            "currency_mismatch": cur_lc != cur_inv,
            "port_mismatch": port_lc != port_bol,
            "amount_exceeds": amt_inv > amt_lc,
        }
        return {
            "task_id": tid,
            "status": "valid",
            "presentation_days": pres_days,
            **discrepancies,
            "compliant": not any(discrepancies.values()),
        }

    CHECK_FNS = {
        "mfg-telematics-driver-safety": check_telematics,
        "mfg-thermal-shipper-packout": check_thermal,
        "mfg-tooling-amortization-sunset": check_tooling,
        "mfg-trailer-cg-tandem-balance": check_trailer,
        "mfg-ucp600-letter-credit-check": check_ucp600,
    }
    return CHECK_FNS


def _init_b3():
    def chk_uld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("uld", "poly", "boxes", "tare", "cap")
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in fields:
                return u.inv(tid, "unknown_field")
        uld = u.str_id(d["uld"])
        tare = u.int_in(d["tare"], 0, 1000000)
        cap = u.int_in(d["cap"], 0, 10000000)
        if uld is None or tare is None or cap is None or tare > cap:
            return u.inv(tid, "bad_type")
        rawpoly = d["poly"]
        if not isinstance(rawpoly, (list, tuple)) or len(rawpoly) < 3 or len(rawpoly) > 64:
            return u.inv(tid, "bad_type")
        pts = []
        for item in rawpoly:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                return u.inv(tid, "bad_type")
            x = u.int_in(item[0], -10000, 10000)
            y = u.int_in(item[1], -10000, 10000)
            if x is None or y is None:
                return u.inv(tid, "bad_type")
            pts.append((x, y))
        rawboxes = d["boxes"]
        if not isinstance(rawboxes, (list, tuple)) or len(rawboxes) > 50:
            return u.inv(tid, "bad_type")
        boxes = []
        ids = set()
        for item in rawboxes:
            if not isinstance(item, dict) or set(item) != {"id", "x", "y", "w", "h", "kg"}:
                return u.inv(tid, "bad_type")
            bid = u.str_id(item["id"])
            x = u.int_in(item["x"], -10000, 10000)
            y = u.int_in(item["y"], -10000, 10000)
            w = u.int_in(item["w"], 1, 10000)
            h = u.int_in(item["h"], 1, 10000)
            kg = u.int_in(item["kg"], 0, 100000)
            if bid is None or x is None or y is None or w is None or h is None or kg is None or bid in ids:
                return u.inv(tid, "bad_type")
            ids.add(bid)
            boxes.append((bid, x, y, w, h, kg))
        def point_in(px, py):
            inside = False
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1) == 0:
                    if min(x1, x2) <= px <= max(x1, x2) and min(y1, y2) <= py <= max(y1, y2):
                        return True
                if (y1 > py) != (y2 > py):
                    dy = y2 - y1
                    side = (x1 - px) * dy + (py - y1) * (x2 - x1)
                    if (side > 0) == (dy > 0):
                        inside = not inside
            return inside
        fit = True
        for _, x, y, w, h, _ in boxes:
            if not (point_in(x, y) and point_in(x + w, y) and point_in(x + w, y + h) and point_in(x, y + h)):
                fit = False
        coll = False
        for i in range(len(boxes)):
            _, x1, y1, w1, h1, _ = boxes[i]
            for j in range(i + 1, len(boxes)):
                _, x2, y2, w2, h2, _ = boxes[j]
                if x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1:
                    coll = True
        gross = tare
        for b in boxes:
            gross += b[5]
        wok = gross <= cap
        return {"task_id": tid, "status": "valid", "uld": uld, "box_count": len(boxes), "gross_kg": gross, "weight_ok": wok, "fit_ok": fit, "collision_free": not coll, "legal": wok and fit and not coll}

    def chk_rvc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("sku", "tv", "vnm", "net", "orig", "non")
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in fields:
                return u.inv(tid, "unknown_field")
        sku = u.str_id(d["sku"])
        tv = u.int_in(d["tv"], 0, 10**12)
        vnm = u.int_in(d["vnm"], 0, 10**12)
        net = u.int_in(d["net"], 0, 10**12)
        orig = u.int_in(d["orig"], 0, 10**12)
        non = u.int_in(d["non"], 0, 10**12)
        if sku is None or tv is None or vnm is None or net is None or orig is None or non is None:
            return u.inv(tid, "bad_type")
        if tv <= 0 or net <= 0 or vnm > tv or vnm > net:
            return u.inv(tid, "bad_type")
        if orig + non != net:
            return u.inv(tid, "tieout")
        tv_bps = u.div_he((tv - vnm) * 10000, tv)
        nc_bps = u.div_he((net - vnm) * 10000, net)
        tv_ok = tv_bps >= 6000
        nc_ok = nc_bps >= 7500
        return {"task_id": tid, "status": "valid", "sku": sku, "tv_rvc_bps": tv_bps, "nc_rvc_bps": nc_bps, "tv_qualifies": tv_ok, "nc_qualifies": nc_ok, "qualified": tv_ok and nc_ok}

    def chk_laytime(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("vessel", "nor", "start", "end", "shex", "rain", "allowed", "rate")
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in fields:
                return u.inv(tid, "unknown_field")
        vessel = u.str_id(d["vessel"])
        nor = u.parse_date(d["nor"])
        start = u.parse_date(d["start"])
        end = u.parse_date(d["end"])
        if vessel is None or nor is None or start is None or end is None:
            return u.inv(tid, "bad_type")
        if not isinstance(d["shex"], bool):
            return u.inv(tid, "bad_type")
        rain = u.int_in(d["rain"], 0, 100000)
        allowed = u.int_in(d["allowed"], 1, 100000)
        rate = u.int_in(d["rate"], 0, 10**8)
        if rain is None or allowed is None or rate is None:
            return u.inv(tid, "bad_type")
        days = (end - start).days
        if days < 0 or days > 3660 or nor > start:
            return u.inv(tid, "bad_type")
        total = days * 24
        weekend = 0
        if d["shex"]:
            from datetime import timedelta
            day = start
            while day < end:
                if day.weekday() >= 5:
                    weekend += 24
                day += timedelta(days=1)
        used = total - weekend - rain
        if used < 0:
            used = 0
        bal = used - allowed
        dem = bal * rate if bal > 0 else 0
        des = u.div_he((-bal) * rate, 2) if bal < 0 else 0
        return {"task_id": tid, "status": "valid", "vessel": vessel, "used_hours": used, "balance_hours": bal, "demurrage_cents": dem, "despatch_cents": des}

    def chk_vmi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("sup", "start", "in", "used", "end", "price", "inv_qty", "inv")
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in fields:
                return u.inv(tid, "unknown_field")
        sup = u.str_id(d["sup"])
        start = u.int_in(d["start"], 0, 10**9)
        inbound = u.int_in(d["in"], 0, 10**9)
        used = u.int_in(d["used"], 0, 10**9)
        end = u.int_in(d["end"], 0, 10**9)
        price = u.int_in(d["price"], 0, 10**8)
        iq = u.int_in(d["inv_qty"], 0, 10**9)
        ic = u.int_in(d["inv"], 0, 10**16)
        if sup is None or start is None or inbound is None or used is None or end is None or price is None or iq is None or ic is None:
            return u.inv(tid, "bad_type")
        if end != start + inbound - used:
            return u.inv(tid, "qty_mismatch")
        expected = used * price
        if iq != used or ic != expected:
            return u.inv(tid, "invoice_mismatch")
        return {"task_id": tid, "status": "valid", "sup": sup, "consumed": used, "expected_cents": expected, "variance_cents": ic - expected}

    def chk_wave(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("wave", "max_totes", "max_wt", "orders")
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in fields:
                return u.inv(tid, "unknown_field")
        wave = u.str_id(d["wave"])
        mt = u.int_in(d["max_totes"], 1, 100)
        mw = u.int_in(d["max_wt"], 1, 10**9)
        orders = d["orders"]
        if wave is None or mt is None or mw is None:
            return u.inv(tid, "bad_type")
        if not isinstance(orders, (list, tuple)) or len(orders) < 1 or len(orders) > 100:
            return u.inv(tid, "bad_type")
        parsed = []
        seen = set()
        for item in orders:
            if not isinstance(item, dict) or set(item) != {"id", "t", "w", "a"}:
                return u.inv(tid, "bad_type")
            oid = u.str_id(item["id"])
            ot = u.int_in(item["t"], 1, 100)
            ow = u.int_in(item["w"], 0, 10**9)
            oa = u.int_in(item["a"], 0, 10000)
            if oid is None or ot is None or ow is None or oa is None or oid in seen:
                return u.inv(tid, "bad_type")
            if ot > mt or ow > mw:
                return u.inv(tid, "order_over_cap")
            seen.add(oid)
            parsed.append((oid, ot, ow, oa))
        carts = []
        cur = []
        tot = 0
        wgt = 0
        for o in parsed:
            if cur and (tot + o[1] > mt or wgt + o[2] > mw):
                carts.append((cur, tot, wgt))
                cur = []
                tot = 0
                wgt = 0
            cur.append(o)
            tot += o[1]
            wgt += o[2]
        if cur:
            carts.append((cur, tot, wgt))
        out = []
        for idx, (items, tsum, wsum) in enumerate(carts):
            ordered = sorted(items, key=lambda z: (z[3], z[0]), reverse=(idx % 2 == 1))
            out.append({"cart": idx + 1, "ids": [z[0] for z in ordered], "totes": tsum, "weight": wsum})
        return {"task_id": tid, "status": "valid", "wave": wave, "cart_count": len(out), "carts": out}

    CHECK_FNS = {
        "mfg-uld-contour-fit-verifier": chk_uld,
        "mfg-usmca-rvc-origin-calc": chk_rvc,
        "mfg-vessel-laytime-demurrage": chk_laytime,
        "mfg-vmi-consignment-usage-tie": chk_vmi,
        "mfg-wave-pick-cart-clustering": chk_wave,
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
