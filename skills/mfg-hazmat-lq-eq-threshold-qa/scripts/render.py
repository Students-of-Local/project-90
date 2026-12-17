#!/usr/bin/env python3
"""Deterministic renderer for mfg-hazmat-lq-eq-threshold-qa."""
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
    def fn_render_hazmat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        mode = d.get("mode")
        pack = d.get("packing")
        if type(mode) is not str or mode not in ("road", "rail", "sea", "air"):
            return u.inv(tid, "bad_mode")
        if type(pack) is not str or pack not in ("lq", "eq"):
            return u.inv(tid, "bad_pack")
        inner = u.int_in(d.get("inner_ml"), 0, 1000000)
        if inner is None:
            return u.inv(tid, "bad_inner")
        outer = u.int_in(d.get("outer_g"), 0, 100000000)
        if outer is None:
            return u.inv(tid, "bad_outer")
        if pack == "eq":
            imax, omax = 30, 1000
        elif mode == "air":
            imax, omax = 1000, 30000
        else:
            imax, omax = 5000, 30000
        iok = inner <= imax
        ook = outer <= omax
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(iok and ook),
            "inner_ok": bool(iok),
            "outer_ok": bool(ook),
            "inner_max": imax,
            "outer_max": omax,
        }

    def fn_render_bay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        a = d.get("class_a")
        b = d.get("class_b")
        cls = ("ox", "fl", "co", "wr", "gen")
        if type(a) is not str or a not in cls or type(b) is not str or b not in cls:
            return u.inv(tid, "bad_cls")
        dist = u.int_in(d.get("dist_m"), 0, 100000)
        if dist is None:
            return u.inv(tid, "bad_dist")
        dike = d.get("dike")
        cab = d.get("cabinet")
        if type(dike) is not str or dike not in ("yes", "no"):
            return u.inv(tid, "bad_flag")
        if type(cab) is not str or cab not in ("yes", "no"):
            return u.inv(tid, "bad_flag")
        if a == b or a == "gen" or b == "gen":
            req = 0
        else:
            pair = (a, b) if a < b else (b, a)
            if pair == ("fl", "ox"):
                req = 10
            elif pair == ("ox", "wr"):
                req = 20
            elif pair == ("co", "ox"):
                req = 5
            elif pair == ("fl", "wr"):
                req = 15
            elif pair == ("co", "fl"):
                req = 8
            elif pair == ("co", "wr"):
                req = 10
            else:
                req = 0
        eff = dist + (5 if dike == "yes" else 0)
        comp = req == 0 or eff >= req or (cab == "yes" and req <= 10)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(comp),
            "required_m": req,
            "effective_m": eff,
        }

    def fn_render_hos150(tid, d, u):
        import math
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        S = 1000000000
        PI = 3141592653
        la1 = u.int_in(d.get("la1"), -900000, 900000)
        lo1 = u.int_in(d.get("lo1"), -1800000, 1800000)
        la2 = u.int_in(d.get("la2"), -900000, 900000)
        lo2 = u.int_in(d.get("lo2"), -1800000, 1800000)
        if la1 is None or lo1 is None or la2 is None or lo2 is None:
            return u.inv(tid, "bad_gps")
        st = u.int_in(d.get("st"), 0, 1439)
        if st is None:
            return u.inv(tid, "bad_st")
        en = u.int_in(d.get("en"), 0, 2879)
        if en is None:
            return u.inv(tid, "bad_en")
        if en < st:
            return u.inv(tid, "bad_win")

        def sin_fp(x):
            x2 = x * x // S
            t = x
            acc = x
            t = t * x2 // S
            acc -= t // 6
            t = t * x2 // S
            acc += t // 120
            t = t * x2 // S
            acc -= t // 5040
            t = t * x2 // S
            acc += t // 362880
            t = t * x2 // S
            acc -= t // 39916800
            return acc

        s1 = sin_fp((la2 - la1) * PI // 3600000)
        s2 = sin_fp((lo2 - lo1) * PI // 3600000)
        c1 = sin_fp(PI // 2 - la1 * PI // 1800000)
        c2 = sin_fp(PI // 2 - la2 * PI // 1800000)
        hav = s1 * s1 // S + ((c1 * c2 // S) * (s2 * s2 // S) // S)
        ls = sin_fp(150 * S // (2 * 3440))
        within = hav <= ls * ls // S
        x = math.isqrt(hav * S) if hav > 0 else 0
        if x > 700000000:
            dist_nm = 99999
        else:
            x2 = x * x // S
            t = x
            acc = x
            t = t * x2 // S
            acc += t // 6
            t = t * x2 // S
            acc += t * 3 // 40
            t = t * x2 // S
            acc += t * 5 // 112
            t = t * x2 // S
            acc += t * 35 // 1152
            t = t * x2 // S
            acc += t * 63 // 2816
            dist_nm = u.div_he(2 * acc * 3440, S)
        duty = en - st
        duty_ok = duty <= 840
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(within and duty_ok),
            "within_150nm": bool(within),
            "duty_ok": bool(duty_ok),
            "distance_nm": dist_nm,
            "duty_min": duty,
        }

    def fn_render_split(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        slp = u.int_in(d.get("sleeper_min"), 0, 1440)
        if slp is None:
            return u.inv(tid, "bad_slp")
        off = u.int_in(d.get("off_min"), 0, 1440)
        if off is None:
            return u.inv(tid, "bad_off")
        duty = u.int_in(d.get("duty_min"), 0, 1440)
        if duty is None:
            return u.inv(tid, "bad_duty")
        drv = u.int_in(d.get("drive_min"), 0, 1440)
        if drv is None:
            return u.inv(tid, "bad_drv")
        qual = slp >= 420 and off >= 120 and (slp >= 480 or off >= 180)
        paused = slp + off if qual else 0
        eff = duty - paused if duty > paused else 0
        rem_win = 840 - eff if eff < 840 else 0
        rem_drv = 660 - drv if drv < 660 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "qualifying": bool(qual),
            "paused_min": paused,
            "remaining_window_min": rem_win,
            "remaining_drive_min": rem_drv,
            "compliant": bool(qual and eff <= 840 and drv <= 660),
        }

    def fn_render_cargo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        msg = d.get("msg")
        if type(msg) is not str or msg not in ("XFWB", "XFFM"):
            return u.inv(tid, "bad_msg")
        uld = d.get("uld")
        codes = (
            "AKE", "AKH", "ALF", "AMD", "AMJ", "AVA", "AYK", "BUL", "DQB", "DPN",
            "FLA", "HMA", "HMR", "LD3", "LD6", "LD8", "PAG", "PGA", "PMC", "PLA",
            "RAP", "RKN", "SAA", "SAF", "SAP", "SEB", "SIP", "SPG", "TWN", "VZA",
        )
        if type(uld) is not str or uld not in codes:
            return u.inv(tid, "bad_uld")
        org = d.get("org")
        dst = d.get("dst")
        if type(org) is not str or len(org) != 3 or not all("A" <= c <= "Z" for c in org):
            return u.inv(tid, "bad_air")
        if type(dst) is not str or len(dst) != 3 or not all("A" <= c <= "Z" for c in dst):
            return u.inv(tid, "bad_air")
        if org == dst:
            return u.inv(tid, "same_air")
        pcs = u.int_in(d.get("pieces"), 1, 100000)
        if pcs is None:
            return u.inv(tid, "bad_pcs")
        pwt = u.int_in(d.get("piece_g"), 1, 1000000)
        if pwt is None:
            return u.inv(tid, "bad_pwt")
        tot = u.int_in(d.get("total_g"), 1, 100000000000)
        if tot is None:
            return u.inv(tid, "bad_tot")
        expected = pcs * pwt
        ok = tot == expected
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(ok),
            "weight_ok": bool(ok),
            "expected_total_g": expected,
        }

    RENDER_FNS = {
        "mfg-hazmat-lq-eq-threshold-qa": fn_render_hazmat,
        "mfg-hazmat-warehouse-matrix": fn_render_bay,
        "mfg-hos-150-airmile-shorthaul": fn_render_hos150,
        "mfg-hos-sleeper-berth-split": fn_render_split,
        "mfg-iata-cargo-xml-uld-lint": fn_render_cargo,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_fairshare(tid, d, u):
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
        t1 = tier1 if tier1 < supply else supply
        rem = supply - t1
        total = sum(orders)
        alloc = [0] * len(orders)
        if total > 0 and rem > 0:
            if rem >= total:
                alloc = list(orders)
                rem_out = rem - total
            else:
                base = [rem * x // total for x in orders]
                left = rem - sum(base)
                idx = sorted(range(len(orders)), key=lambda i: (-(rem * orders[i] % total), i))
                for i in idx[:left]:
                    base[i] += 1
                alloc = base
                rem_out = 0
        else:
            rem_out = rem
        return {
            "task_id": tid, "status": "valid", "tier1_allocated": t1,
            "tier1_shortfall": tier1 - t1, "tier2_allocations": alloc,
            "unallocated": rem_out,
            "conserved": t1 + sum(alloc) + rem_out == supply,
        }

    def fn_render_lotsizing(tid, d, u):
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
        i = 0
        sm_orders = []
        sm_cost = 0
        while i < n:
            if dem[i] == 0:
                i += 1
                continue
            best_total = None
            best_m = 1
            hold = 0
            m = 1
            while i + m <= n:
                if m > 1:
                    hold += H * dem[i + m - 1] * (m - 1)
                total = S + hold
                if best_total is None or total * best_m <= best_total * m:
                    best_total = total
                    best_m = m
                else:
                    break
                m += 1
            sm_orders.append(sum(dem[i:i + best_m]))
            sm_cost += best_total
            i += best_m
        dp = [None] * (n + 1)
        choice = [(0, False)] * (n + 1)
        dp[0] = 0
        for i in range(1, n + 1):
            best = None
            bchoice = (0, False)
            for j in range(i):
                lot_q = sum(dem[j:i])
                if lot_q == 0:
                    cand = dp[j]
                    is_ord = False
                else:
                    hold = 0
                    for k in range(j, i):
                        hold += H * dem[k] * (k - j)
                    cand = dp[j] + S + hold
                    is_ord = True
                if best is None or cand < best:
                    best = cand
                    bchoice = (j, is_ord)
            dp[i] = best
            choice[i] = bchoice
        i = n
        ww_orders = []
        while i > 0:
            j, is_ord = choice[i]
            if is_ord:
                ww_orders.append(sum(dem[j:i]))
            i = j
        ww_orders.reverse()
        lfl = sum(1 for q in dem if q > 0) * S
        return {
            "task_id": tid, "status": "valid", "optimal_cost": dp[n],
            "silver_meal_cost": sm_cost, "lot_for_lot_cost": lfl,
            "optimal_orders": ww_orders, "silver_meal_orders": sm_orders,
            "beats_lfl": dp[n] <= lfl, "ww_beats_or_equals_sm": dp[n] <= sm_cost,
        }

    def fn_render_split_fc(tid, d, u):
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
        total_stock = sum(stock)
        total_dem = sum(orders)
        if total_stock < total_dem:
            return u.inv(tid, "insufficient_stock")
        n = len(orders)
        m = len(stock)
        o_sum = [0] * (1 << n)
        o_cnt = [0] * (1 << n)
        for om in range(1, 1 << n):
            lsb = om & -om
            idx = lsb.bit_length() - 1
            o_sum[om] = o_sum[om ^ lsb] + orders[idx]
            o_cnt[om] = o_cnt[om ^ lsb] + 1
        f_sum = [0] * (1 << m)
        f_cnt = [0] * (1 << m)
        f_pos = [True] * (1 << m)
        for fm in range(1, 1 << m):
            lsb = fm & -fm
            idx = lsb.bit_length() - 1
            f_sum[fm] = f_sum[fm ^ lsb] + stock[idx]
            f_cnt[fm] = f_cnt[fm ^ lsb] + 1
            f_pos[fm] = f_pos[fm ^ lsb] and (stock[idx] > 0)

        def nwc_rows(om, fm):
            oi_list = [i for i in range(n) if (om >> i) & 1]
            fj_list = [j for j in range(m) if (fm >> j) & 1]
            rows = {}
            oi = 0
            fj = 0
            need = orders[oi_list[0]]
            avail = stock[fj_list[0]]
            cur = [0] * m
            ships = 0
            while oi < len(oi_list):
                take = need if need < avail else avail
                cur[fj_list[fj]] += take
                ships += 1
                need -= take
                avail -= take
                if need == 0:
                    rows[oi_list[oi]] = tuple(cur)
                    oi += 1
                    if oi < len(oi_list):
                        need = orders[oi_list[oi]]
                        cur = [0] * m
                if avail == 0 and oi < len(oi_list):
                    fj += 1
                    avail = stock[fj_list[fj]]
            return ships, rows

        full_f = (1 << m) - 1
        dp = {(0, 0): (0, ())}
        for om in range(1, 1 << n):
            pivot = om & -om
            sub_o = om
            while sub_o:
                if sub_o & pivot:
                    rem_o = om ^ sub_o
                    need_s = o_sum[sub_o]
                    for sub_f in range(1, 1 << m):
                        if not f_pos[sub_f] or f_sum[sub_f] < need_s:
                            continue
                        ships_c, rows_c = nwc_rows(sub_o, sub_f)
                        comp_f = full_f ^ sub_f
                        rem_f = comp_f
                        while True:
                            prev = dp.get((rem_o, rem_f))
                            if prev is not None:
                                p_ship, p_rows = prev
                                tot_ship = p_ship + ships_c
                                nf = rem_f | sub_f
                                cur_best = dp.get((om, nf))
                                if cur_best is None or tot_ship <= cur_best[0]:
                                    merged = dict(p_rows)
                                    merged.update(rows_c)
                                    m_tuple = tuple(sorted(merged.items()))
                                    cand_key = (tot_ship, m_tuple)
                                    if cur_best is None or cand_key < cur_best:
                                        dp[(om, nf)] = cand_key
                            if rem_f == 0:
                                break
                            rem_f = (rem_f - 1) & comp_f
                sub_o = (sub_o - 1) & om

        full_o = (1 << n) - 1
        best_ans = None
        for fm in range(1, 1 << m):
            cand = dp.get((full_o, fm))
            if cand is not None and (best_ans is None or cand < best_ans):
                best_ans = cand
        if best_ans is None:
            return u.inv(tid, "infeasible")
        best_ship, row_items = best_ans
        out = [list(r) for _, r in row_items]
        return {
            "task_id": tid, "status": "valid", "allocations": out,
            "min_shipments": best_ship, "total_shipments": best_ship,
            "total_stock": total_stock, "total_demand": total_dem,
            "conserved": all(sum(out[k]) == orders[k] for k in range(n)),
        }

    def fn_render_moq(tid, d, u):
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
        sups = []
        ids = []
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_supplier")
            if any(k not in ("id", "moq", "cap", "tiers") for k in item):
                return u.inv(tid, "bad_supplier")
            if any(k not in item or item[k] is None for k in ("id", "moq", "cap", "tiers")):
                return u.inv(tid, "bad_supplier")
            sid = u.str_id(item["id"])
            if sid is None:
                return u.inv(tid, "bad_supplier")
            moq = u.int_in(item["moq"], 0, 10 ** 6)
            cap = u.int_in(item["cap"], 0, 10 ** 6)
            if moq is None or cap is None or cap < moq:
                return u.inv(tid, "bad_supplier")
            tr = item["tiers"]
            if not isinstance(tr, list) or len(tr) < 1 or len(tr) > 10:
                return u.inv(tid, "bad_supplier")
            tiers = []
            prev = -1
            for p in tr:
                if not isinstance(p, list) or len(p) != 2:
                    return u.inv(tid, "bad_supplier")
                mq = u.int_in(p[0], 0, 10 ** 6)
                uc = u.int_in(p[1], 1, 10 ** 9)
                if mq is None or uc is None or mq <= prev:
                    return u.inv(tid, "bad_supplier")
                prev = mq
                tiers.append((mq, uc))
            low = moq if moq > 1 else 1
            if tiers[0][0] > low:
                return u.inv(tid, "bad_supplier")
            ids.append(sid)
            sups.append((sid, moq, cap, tiers))
        if len(set(ids)) != len(ids):
            return u.inv(tid, "bad_supplier")
        dp = {0: (0, ())}
        for sid, moq, cap, tiers in sups:
            low = moq if moq > 1 else 1
            qset = {0}
            if cap >= low:
                if moq > demand:
                    qset.add(moq)
                else:
                    for q in range(low, min(cap, demand) + 1):
                        qset.add(q)
                above_lo = low if low > demand + 1 else demand + 1
                for mq, _ in tiers:
                    if above_lo <= mq <= cap:
                        qset.add(mq)
            qs = sorted(qset)
            opts = []
            for q in qs:
                if q == 0:
                    opts.append((0, 0))
                else:
                    unit = tiers[0][1]
                    for mq, uc in tiers:
                        if mq <= q:
                            unit = uc
                    opts.append((q, q * unit))
            ndp = {}
            for q0, (c0, aw) in dp.items():
                for qi, ci in opts:
                    nq = q0 + qi
                    if nq > demand:
                        nq = demand
                    nc = c0 + ci
                    nw = aw + (qi,)
                    old = ndp.get(nq)
                    if old is None or (nc, nw) < old:
                        ndp[nq] = (nc, nw)
            dp = ndp
        res = dp.get(demand)
        if res is None:
            return u.inv(tid, "infeasible")
        cost, qtys = res
        awards = []
        total_qty = 0
        for idx, q in enumerate(qtys):
            if q > 0:
                sid, moq, cap, tiers = sups[idx]
                unit = tiers[0][1]
                for mq, uc in tiers:
                    if mq <= q:
                        unit = uc
                awards.append([sid, q, q * unit])
                total_qty += q
        return {
            "task_id": tid, "status": "valid", "total_cost_cents": cost,
            "total_qty": total_qty, "awards": awards,
            "demand_met": total_qty >= demand,
        }

    def fn_render_scar(tid, d, u):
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
        pages = []
        held = []
        open_cnt = 0
        allowed = ("supplier", "opened", "severity", "containment", "root_cause", "verification")
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_scar")
            if any(k not in allowed for k in item):
                return u.inv(tid, "bad_scar")
            if any(k not in item or item[k] is None for k in ("supplier", "opened", "severity")):
                return u.inv(tid, "bad_scar")
            sup = u.str_id(item["supplier"])
            if sup is None:
                return u.inv(tid, "bad_scar")
            opened = u.parse_date(item["opened"])
            if opened is None:
                return u.inv(tid, "bad_scar_date")
            if opened > as_of:
                return u.inv(tid, "opened_after_as_of")
            sev = u.str_id(item["severity"])
            if sev not in ("critical", "standard"):
                return u.inv(tid, "bad_severity")
            dd = {}
            for k in ("containment", "root_cause", "verification"):
                v = item.get(k)
                if v is None:
                    dd[k] = None
                else:
                    dt = u.parse_date(v)
                    if dt is None or dt < opened or dt > as_of:
                        return u.inv(tid, "bad_scar_date")
                    dd[k] = dt
            age = (as_of - opened).days
            cd = (dd["containment"] - opened).days if dd["containment"] is not None else age
            rd = (dd["root_cause"] - opened).days if dd["root_cause"] is not None else age
            vd = (dd["verification"] - opened).days if dd["verification"] is not None else age
            co = cd > 15
            ro = rd > 30
            vo = vd > 60
            is_open = dd["verification"] is None
            if is_open:
                open_cnt += 1
            if sev == "critical" and is_open and (co or ro or vo):
                held.append(sup)
            pages.append({
                "supplier": sup, "age_days": age, "containment_days": cd,
                "root_cause_days": rd, "verification_days": vd,
                "containment_overdue": co, "root_cause_overdue": ro,
                "verification_overdue": vo, "open": is_open,
            })
        hold_list = sorted(set(held))
        return {
            "task_id": tid, "status": "valid", "rows": pages,
            "open_scar_count": open_cnt, "payment_hold": bool(hold_list),
            "payment_hold_suppliers": hold_list,
        }

    RENDER_FNS = {
        "mfg-shortage-fairshare-alloc": fn_render_fairshare,
        "mfg-silver-meal-lotsizing-opt": fn_render_lotsizing,
        "mfg-split-shipment-fc-opt": fn_render_split_fc,
        "mfg-supplier-moq-tier-compare": fn_render_moq,
        "mfg-supplier-scar-aging-gate": fn_render_scar,
    }
    return RENDER_FNS


def _init_b2():
    def _bad(tid, u):
        return u.inv(tid, "bad_input")

    def _tele_calc(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        tj = "telemetry" in d
        tc = "telemetry_csv" in d
        if tj == tc:
            return _bad(tid, u)
        rows = []
        if tc:
            parsed = u.parse_csv(d.get("telemetry_csv"), ("driver_id", "miles", "idle_sec", "speeding", "hard_brakes"), 20)
            if parsed is None or not parsed:
                return _bad(tid, u)
            for r in parsed:
                did = u.str_id(r[0], 40)
                miles = u.csv_int(r[1], 1, 1000000)
                idle = u.csv_int(r[2], 0, 100000000)
                spd = u.csv_int(r[3], 0, 100000)
                hb = u.csv_int(r[4], 0, 100000)
                if did is None or miles is None or idle is None or spd is None or hb is None:
                    return _bad(tid, u)
                rows.append((did, miles, idle, spd, hb))
        else:
            raw = d.get("telemetry")
            if type(raw) is not list or not raw or len(raw) > 20:
                return _bad(tid, u)
            for r in raw:
                if type(r) is not list or len(r) != 5:
                    return _bad(tid, u)
                did = u.str_id(r[0], 40)
                miles = u.int_in(r[1], 1, 1000000)
                idle = u.int_in(r[2], 0, 100000000)
                spd = u.int_in(r[3], 0, 100000)
                hb = u.int_in(r[4], 0, 100000)
                if did is None or miles is None or idle is None or spd is None or hb is None:
                    return _bad(tid, u)
                rows.append((did, miles, idle, spd, hb))
        seen = set()
        miles = idle = spd = hb = 0
        for did, mi, idl, sp, h in rows:
            if did in seen:
                return _bad(tid, u)
            seen.add(did)
            miles += mi
            idle += idl
            spd += sp
            hb += h
        if miles <= 0:
            return _bad(tid, u)
        events = u.div_he((spd + hb) * 1000, miles)
        weighted = u.div_he((spd * 2 + hb * 5) * 1000, miles)
        idle_fuel = u.div_he(idle * 500, 3600)
        score = 100 - weighted
        if score < 0:
            score = 0
        return {
            "task_id": tid,
            "status": "valid",
            "drivers": len(rows),
            "total_miles": miles,
            "events_per_1000_miles": events,
            "weighted_incidents_per_1000_miles": weighted,
            "idle_fuel_milligal": idle_fuel,
            "safety_score": score,
            "mile_tieout": miles == sum(r[1] for r in rows),
        }

    def render_telematics(tid, d, u):
        return _tele_calc(tid, d, u)

    def _thermal_calc(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        temps = d.get("ambient_f")
        setp = u.int_in(d.get("setpoint_f"), 0, 120)
        area = u.int_in(d.get("area_sqft"), 1, 1000000)
        rval = u.int_in(d.get("box_r"), 1, 10000)
        pcm = u.int_in(d.get("pcm_kj"), 1, 1000000000)
        transit = u.int_in(d.get("transit_hours"), 1, 1000)
        if type(temps) is not list or not temps or len(temps) > 24:
            return _bad(tid, u)
        if setp is None or area is None or rval is None or pcm is None or transit is None:
            return _bad(tid, u)
        delta_sum = 0
        for t in temps:
            tv = u.int_in(t, -40, 140)
            if tv is None:
                return _bad(tid, u)
            if tv > setp:
                delta_sum += tv - setp
        ua_milli = u.div_he(area * 1000, rval)
        heat_mbtu = ua_milli * delta_sum
        capacity_mbtu = u.div_he(pcm * 1000000, 1055)
        n = len(temps)
        if heat_mbtu > 0:
            hold_hours = u.div_he(capacity_mbtu * n, heat_mbtu)
        else:
            hold_hours = 1000000
        return {
            "task_id": tid,
            "status": "valid",
            "ua_milli_btu_per_hour_f": ua_milli,
            "heat_gain_mbtu": heat_mbtu,
            "pcm_capacity_mbtu": capacity_mbtu,
            "hold_hours": hold_hours,
            "meets_hold": hold_hours >= transit,
            "transit_hours": transit,
        }

    def render_thermal(tid, d, u):
        return _thermal_calc(tid, d, u)

    def _tooling_calc(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        capex = u.int_in(d.get("capex_cents"), 1, 1000000000000000)
        adder = u.int_in(d.get("adder_cents"), 1, 1000000000000)
        recs = d.get("receipts")
        if capex is None or adder is None or type(recs) is not list or not recs or len(recs) > 50:
            return _bad(tid, u)
        parsed = []
        for r in recs:
            if type(r) is not list or len(r) != 3:
                return _bad(tid, u)
            po = u.str_id(r[0], 40)
            sku = u.str_id(r[1], 40)
            qty = u.int_in(r[2], 1, 1000000000)
            if po is None or sku is None or qty is None:
                return _bad(tid, u)
            parsed.append((po, sku, qty))
        payback_units = (capex + adder - 1) // adder
        cum = 0
        sunset_line = 0
        reached = False
        for idx, (po, sku, qty) in enumerate(parsed, 1):
            cum += qty
            if not reached and cum * adder >= capex:
                reached = True
                sunset_line = idx
        recovered = cum * adder
        if recovered > capex:
            recovered = capex
        return {
            "task_id": tid,
            "status": "valid",
            "payback_units": payback_units,
            "total_units": cum,
            "recovered_cents": recovered,
            "unearned_cents": capex - recovered,
            "sunset_reached": reached,
            "sunset_line": sunset_line,
            "lines": len(parsed),
        }

    def render_tooling(tid, d, u):
        return _tooling_calc(tid, d, u)

    def _trailer_calc(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        tare = u.int_in(d.get("tare_lbs"), 1, 30000)
        tare_x = u.int_in(d.get("tare_cg_x_in"), -200, 500)
        wb = u.int_in(d.get("wheelbase_in"), 100, 700)
        loads = d.get("loads")
        if tare is None or tare_x is None or wb is None:
            return _bad(tid, u)
        if type(loads) is not list or not loads or len(loads) > 50:
            return _bad(tid, u)
        total = tare
        moment = tare * tare_x
        for r in loads:
            if type(r) is not list or len(r) != 2:
                return _bad(tid, u)
            w = u.int_in(r[0], 1, 60000)
            x = u.int_in(r[1], -200, 600)
            if w is None or x is None:
                return _bad(tid, u)
            total += w
            moment += w * x
        tandem = u.div_he(moment, wb)
        fifth = total - tandem
        within = 0 <= fifth <= 34000 and 0 <= tandem <= 34000
        return {
            "task_id": tid,
            "status": "valid",
            "total_lbs": total,
            "fifth_wheel_lbs": fifth,
            "tandem_lbs": tandem,
            "within_limit": within,
            "balanced": fifth + tandem == total,
        }

    def render_trailer(tid, d, u):
        return _trailer_calc(tid, d, u)

    def _ucp_calc(tid, d, u):
        if type(d) is not dict:
            return _bad(tid, u)
        ship_by = u.parse_date(d.get("ship_by"))
        bol_ship = u.parse_date(d.get("bol_ship_date"))
        present = u.parse_date(d.get("presentation_date"))
        expiry = u.parse_date(d.get("expiry_date"))
        lc_cur = u.str_id(d.get("lc_currency"), 10)
        inv_cur = u.str_id(d.get("invoice_currency"), 10)
        lc_port = u.str_id(d.get("lc_port"), 40)
        bol_port = u.str_id(d.get("bol_port"), 40)
        lc_amt = u.int_in(d.get("lc_amount_cents"), 1, 1000000000000000)
        inv_amt = u.int_in(d.get("invoice_amount_cents"), 1, 1000000000000000)
        if (ship_by is None or bol_ship is None or present is None or expiry is None
                or lc_cur is None or inv_cur is None or lc_port is None or bol_port is None
                or lc_amt is None or inv_amt is None):
            return _bad(tid, u)
        late_shipment = bol_ship > ship_by
        days = (present - bol_ship).days
        late_presentation = days > 21
        expired = present > expiry
        currency_mismatch = lc_cur != inv_cur
        port_mismatch = lc_port != bol_port
        amount_exceeds = inv_amt > lc_amt
        compliant = not (late_shipment or late_presentation or expired or currency_mismatch or port_mismatch or amount_exceeds)
        return {
            "task_id": tid,
            "status": "valid",
            "presentation_days": days,
            "late_shipment": late_shipment,
            "late_presentation": late_presentation,
            "expired": expired,
            "currency_mismatch": currency_mismatch,
            "port_mismatch": port_mismatch,
            "amount_exceeds": amount_exceeds,
            "compliant": compliant,
        }

    def render_ucp600(tid, d, u):
        return _ucp_calc(tid, d, u)

    RENDER_FNS = {
        "mfg-telematics-driver-safety": render_telematics,
        "mfg-thermal-shipper-packout": render_thermal,
        "mfg-tooling-amortization-sunset": render_tooling,
        "mfg-trailer-cg-tandem-balance": render_trailer,
        "mfg-ucp600-letter-credit-check": render_ucp600,
    }
    return RENDER_FNS


def _init_b3():
    def fn_uld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("uld", "poly", "boxes", "tare", "cap")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "unknown_field")
        uld = u.str_id(d["uld"])
        tare = u.int_in(d["tare"], 0, 1000000)
        cap = u.int_in(d["cap"], 0, 10000000)
        if uld is None or tare is None or cap is None or tare > cap:
            return u.inv(tid, "bad_type")
        poly = d["poly"]
        if not isinstance(poly, (list, tuple)) or not (3 <= len(poly) <= 64):
            return u.inv(tid, "bad_type")
        pts = []
        for p in poly:
            if not isinstance(p, (list, tuple)) or len(p) != 2:
                return u.inv(tid, "bad_type")
            px = u.int_in(p[0], -10000, 10000)
            py = u.int_in(p[1], -10000, 10000)
            if px is None or py is None:
                return u.inv(tid, "bad_type")
            pts.append((px, py))
        boxes = d["boxes"]
        if not isinstance(boxes, (list, tuple)) or len(boxes) > 50:
            return u.inv(tid, "bad_type")
        parsed = []
        seen = set()
        for b in boxes:
            if not isinstance(b, dict) or set(b) != {"id", "x", "y", "w", "h", "kg"}:
                return u.inv(tid, "bad_type")
            bid = u.str_id(b["id"])
            bx = u.int_in(b["x"], -10000, 10000)
            by = u.int_in(b["y"], -10000, 10000)
            bw = u.int_in(b["w"], 1, 10000)
            bh = u.int_in(b["h"], 1, 10000)
            kg = u.int_in(b["kg"], 0, 100000)
            if bid is None or bx is None or by is None or bw is None or bh is None or kg is None or bid in seen:
                return u.inv(tid, "bad_type")
            seen.add(bid)
            parsed.append((bid, bx, by, bw, bh, kg))
        def inside(px, py):
            ins = False
            n = len(pts)
            for i in range(n):
                ax, ay = pts[i]
                bx2, by2 = pts[(i + 1) % n]
                cr = (bx2 - ax) * (py - ay) - (by2 - ay) * (px - ax)
                if cr == 0 and min(ax, bx2) <= px <= max(ax, bx2) and min(ay, by2) <= py <= max(ay, by2):
                    return True
                if (ay > py) != (by2 > py):
                    dy = by2 - ay
                    num = (ax - px) * dy + (py - ay) * (bx2 - ax)
                    if (num > 0) == (dy > 0):
                        ins = not ins
            return ins
        fit = True
        for _, bx, by, bw, bh, _ in parsed:
            for cx, cy in ((bx, by), (bx + bw, by), (bx + bw, by + bh), (bx, by + bh)):
                if not inside(cx, cy):
                    fit = False
        coll = False
        for i in range(len(parsed)):
            _, ax, ay, aw, ah, _ = parsed[i]
            for j in range(i + 1, len(parsed)):
                _, bx, by, bw, bh, _ = parsed[j]
                if ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
                    coll = True
        gross = tare + sum(o[5] for o in parsed)
        wok = gross <= cap
        return {"task_id": tid, "status": "valid", "uld": uld, "box_count": len(parsed), "gross_kg": gross, "weight_ok": wok, "fit_ok": fit, "collision_free": not coll, "legal": wok and fit and not coll}

    def fn_rvc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("sku", "tv", "vnm", "net", "orig", "non")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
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

    def fn_laytime(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("vessel", "nor", "start", "end", "shex", "rain", "allowed", "rate")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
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
        wkend = 0
        if d["shex"]:
            from datetime import timedelta
            cur = start
            while cur < end:
                if cur.weekday() >= 5:
                    wkend += 24
                cur += timedelta(days=1)
        used = total - wkend - rain
        if used < 0:
            used = 0
        bal = used - allowed
        dem = bal * rate if bal > 0 else 0
        des = u.div_he((-bal) * rate, 2) if bal < 0 else 0
        return {"task_id": tid, "status": "valid", "vessel": vessel, "used_hours": used, "balance_hours": bal, "demurrage_cents": dem, "despatch_cents": des}

    def fn_vmi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("sup", "start", "in", "used", "end", "price", "inv_qty", "inv")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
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

    def fn_wave(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("wave", "max_totes", "max_wt", "orders")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "unknown_field")
        wave = u.str_id(d["wave"])
        mt = u.int_in(d["max_totes"], 1, 100)
        mw = u.int_in(d["max_wt"], 1, 10**9)
        orders = d["orders"]
        if wave is None or mt is None or mw is None:
            return u.inv(tid, "bad_type")
        if not isinstance(orders, (list, tuple)) or not (1 <= len(orders) <= 100):
            return u.inv(tid, "bad_type")
        parsed = []
        seen = set()
        for o in orders:
            if not isinstance(o, dict) or set(o) != {"id", "t", "w", "a"}:
                return u.inv(tid, "bad_type")
            oid = u.str_id(o["id"])
            ot = u.int_in(o["t"], 1, 100)
            ow = u.int_in(o["w"], 0, 10**9)
            oa = u.int_in(o["a"], 0, 10000)
            if oid is None or ot is None or ow is None or oa is None or oid in seen:
                return u.inv(tid, "bad_type")
            if ot > mt or ow > mw:
                return u.inv(tid, "order_over_cap")
            seen.add(oid)
            parsed.append((oid, ot, ow, oa))
        carts = []
        cur = []
        ct = 0
        cw = 0
        for o in parsed:
            if cur and (ct + o[1] > mt or cw + o[2] > mw):
                carts.append((cur, ct, cw))
                cur, ct, cw = [], 0, 0
            cur.append(o)
            ct += o[1]
            cw += o[2]
        if cur:
            carts.append((cur, ct, cw))
        out = []
        for i, (items, tot, wt) in enumerate(carts):
            seq = sorted(items, key=lambda x: (x[3], x[0]), reverse=(i % 2 == 1))
            out.append({"cart": i + 1, "ids": [x[0] for x in seq], "totes": tot, "weight": wt})
        return {"task_id": tid, "status": "valid", "wave": wave, "cart_count": len(out), "carts": out}

    RENDER_FNS = {
        "mfg-uld-contour-fit-verifier": fn_uld,
        "mfg-usmca-rvc-origin-calc": fn_rvc,
        "mfg-vessel-laytime-demurrage": fn_laytime,
        "mfg-vmi-consignment-usage-tie": fn_vmi,
        "mfg-wave-pick-cart-clustering": fn_wave,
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
