#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-cif-110pct-marine-insure."""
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
  "mfg-cif-110pct-marine-insure": "mfg-cif-110pct-marine-insure",
  "mfg-class7-ti-csi-overpack": "mfg-class7-ti-csi-overpack",
  "mfg-cmr-road-note-extract": "mfg-cmr-road-note-extract",
  "mfg-cmrt-3tg-smelter-audit": "mfg-cmrt-3tg-smelter-audit",
  "mfg-cold-chain-mkt-arrhenius": "mfg-cold-chain-mkt-arrhenius",
  "mfg-commodity-index-surcharge": "mfg-commodity-index-surcharge",
  "mfg-crossdock-inbound-match": "mfg-crossdock-inbound-match",
  "mfg-croston-intermittent-calc": "mfg-croston-intermittent-calc",
  "mfg-customs-broker-fee-audit": "mfg-customs-broker-fee-audit",
  "mfg-cycle-count-variance-audit": "mfg-cycle-count-variance-audit",
  "mfg-ppv-fx-variance-decomp": "mfg-ppv-fx-variance-decomp",
  "mfg-reefer-setpoint-return-air": "mfg-reefer-setpoint-return-air",
  "mfg-rma-reverse-logistics-tie": "mfg-rma-reverse-logistics-tie",
  "mfg-rtv-disposition-mass-tie": "mfg-rtv-disposition-mass-tie",
  "mfg-safety-stock-sqrt-pooling": "mfg-safety-stock-sqrt-pooling",
  "mfg-weight-distance-kyu-hut": "mfg-weight-distance-kyu-hut",
  "mfg-yard-trailer-dwell-reconcile": "mfg-yard-trailer-dwell-reconcile",
  "mfg-zone-skipping-hub-breakeven": "mfg-zone-skipping-hub-breakeven",
  "pallet-cube-load-calc": "pallet-cube-load-calc",
  "supplier-otif-scorecard": "supplier-otif-scorecard"
}
REQ_FIELDS = {
  "mfg-cif-110pct-marine-insure": [
    "fob_cents",
    "freight_cents",
    "rate_bps"
  ],
  "mfg-class7-ti-csi-overpack": [
    "packages"
  ],
  "mfg-cmr-road-note-extract": [
    "sender",
    "carrier",
    "departure_date",
    "delivery_date",
    "border_date",
    "adr",
    "gross_kg",
    "axle_count"
  ],
  "mfg-cmrt-3tg-smelter-audit": [
    "supplier_id"
  ],
  "mfg-cold-chain-mkt-arrhenius": [
    "logger_id"
  ],
  "mfg-commodity-index-surcharge": [
    "part_id",
    "weight_g",
    "prior_idx",
    "curr_idx",
    "rec_pct",
    "base_c"
  ],
  "mfg-crossdock-inbound-match": [
    "po_id",
    "inbound",
    "store_a",
    "store_b",
    "cap_c"
  ],
  "mfg-croston-intermittent-calc": [
    "sku",
    "alpha_pct",
    "demands"
  ],
  "mfg-customs-broker-fee-audit": [
    "entry_id",
    "lines",
    "free",
    "line_c",
    "bond_c",
    "disb_c",
    "pct",
    "cap_c",
    "inv_c"
  ],
  "mfg-cycle-count-variance-audit": [
    "wh",
    "tol_units",
    "tol_cents",
    "counts"
  ],
  "mfg-ppv-fx-variance-decomp": [
    "qty",
    "std_cost",
    "fx_price",
    "std_fx",
    "act_fx",
    "gl_total",
    "ap_total"
  ],
  "mfg-reefer-setpoint-return-air": [
    "defrost_min"
  ],
  "mfg-rma-reverse-logistics-tie": [
    "track",
    "scan",
    "total",
    "label",
    "pct",
    "ok",
    "refund"
  ],
  "mfg-rtv-disposition-mass-tie": [
    "rec",
    "restock",
    "refurb",
    "scrap",
    "hold",
    "uc",
    "memo"
  ],
  "mfg-safety-stock-sqrt-pooling": [
    "z",
    "h"
  ],
  "mfg-weight-distance-kyu-hut": [
    "record_id"
  ],
  "mfg-yard-trailer-dwell-reconcile": [
    "record_id"
  ],
  "mfg-zone-skipping-hub-breakeven": [
    "record_id"
  ],
  "pallet-cube-load-calc": [
    "record_id"
  ],
  "supplier-otif-scorecard": [
    "record_id"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-cif-110pct-marine-insure": [
    "fob_cents",
    "freight_cents",
    "rate_bps"
  ],
  "mfg-class7-ti-csi-overpack": [
    "packages"
  ],
  "mfg-cmr-road-note-extract": [
    "adr",
    "axle_count",
    "border_date",
    "carrier",
    "delivery_date",
    "departure_date",
    "gross_kg",
    "sender"
  ],
  "mfg-cmrt-3tg-smelter-audit": [
    "cmrt_csv",
    "smelters",
    "supplier_id"
  ],
  "mfg-cold-chain-mkt-arrhenius": [
    "logger_id",
    "readings",
    "readings_csv"
  ],
  "mfg-commodity-index-surcharge": [
    "base_c",
    "curr_idx",
    "part_id",
    "prior_idx",
    "rec_pct",
    "weight_g"
  ],
  "mfg-crossdock-inbound-match": [
    "cap_c",
    "inbound",
    "po_id",
    "store_a",
    "store_b"
  ],
  "mfg-croston-intermittent-calc": [
    "alpha_pct",
    "demands",
    "demands_csv",
    "sku"
  ],
  "mfg-customs-broker-fee-audit": [
    "bond_c",
    "cap_c",
    "disb_c",
    "entry_id",
    "free",
    "inv_c",
    "line_c",
    "lines",
    "pct"
  ],
  "mfg-cycle-count-variance-audit": [
    "counts",
    "counts_csv",
    "tol_cents",
    "tol_units",
    "wh"
  ],
  "mfg-ppv-fx-variance-decomp": [
    "act_fx",
    "ap_total",
    "fx_price",
    "gl_total",
    "qty",
    "std_cost",
    "std_fx"
  ],
  "mfg-reefer-setpoint-return-air": [
    "defrost_min",
    "readings",
    "readings_csv"
  ],
  "mfg-rma-reverse-logistics-tie": [
    "label",
    "ok",
    "pct",
    "refund",
    "scan",
    "total",
    "track"
  ],
  "mfg-rtv-disposition-mass-tie": [
    "hold",
    "memo",
    "rec",
    "refurb",
    "restock",
    "scrap",
    "uc"
  ],
  "mfg-safety-stock-sqrt-pooling": [
    "h",
    "sigmas",
    "sigmas_csv",
    "z"
  ],
  "mfg-weight-distance-kyu-hut": [
    "legs",
    "legs_csv",
    "record_id"
  ],
  "mfg-yard-trailer-dwell-reconcile": [
    "moves",
    "record_id",
    "yard"
  ],
  "mfg-zone-skipping-hub-breakeven": [
    "linehaul_cents",
    "orders",
    "orders_csv",
    "record_id"
  ],
  "pallet-cube-load-calc": [
    "carton_g",
    "carton_h",
    "carton_l",
    "carton_w",
    "max_gross",
    "max_h",
    "max_pallets",
    "pallet_l",
    "pallet_w",
    "qty",
    "record_id",
    "tare_g"
  ],
  "supplier-otif-scorecard": [
    "lines",
    "lines_csv",
    "record_id"
  ]
}.items()}
CSV_MODES = {
  "mfg-cmrt-3tg-smelter-audit": [
    "smelters",
    "cmrt_csv"
  ],
  "mfg-cold-chain-mkt-arrhenius": [
    "readings",
    "readings_csv"
  ],
  "mfg-croston-intermittent-calc": [
    "demands",
    "demands_csv"
  ],
  "mfg-cycle-count-variance-audit": [
    "counts",
    "counts_csv"
  ],
  "mfg-reefer-setpoint-return-air": [
    "readings",
    "readings_csv"
  ],
  "mfg-safety-stock-sqrt-pooling": [
    "sigmas",
    "sigmas_csv"
  ],
  "mfg-weight-distance-kyu-hut": [
    "legs",
    "legs_csv"
  ],
  "mfg-zone-skipping-hub-breakeven": [
    "orders",
    "orders_csv"
  ],
  "supplier-otif-scorecard": [
    "lines",
    "lines_csv"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_cif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for key in ("fob_cents", "freight_cents", "rate_bps"):
            if d.get(key) is None:
                miss.append(key)
        if miss:
            return u.need(tid, miss)
        f = u.int_in(d.get("fob_cents"), 0, 1000000000000)
        if f is None:
            return u.inv(tid, "bad_fob")
        fr = u.int_in(d.get("freight_cents"), 0, 1000000000000)
        if fr is None:
            return u.inv(tid, "bad_freight")
        r = u.int_in(d.get("rate_bps"), 1, 9000)
        if r is None:
            return u.inv(tid, "bad_rate")
        divisor = 100000 - 11 * r
        if divisor <= 0:
            return u.inv(tid, "bad_rate")
        total = f + fr
        ins = u.div_he(11 * total * 10000, divisor)
        prem = u.div_he(ins * r, 10000)
        return {"task_id": tid, "status": "valid", "fob_cents": f, "freight_cents": fr, "rate_bps": r, "insured_cents": ins, "premium_cents": prem, "cif_cents": total + prem}

    def fn_check_ti(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("packages") is None:
            return u.need(tid, ["packages"])
        items = d.get("packages")
        if not isinstance(items, list) or len(items) == 0 or len(items) > 50:
            return u.inv(tid, "bad_packages")
        ti_sum = 0
        csi_sum = 0
        for row in items:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_package")
            a = u.int_in(row.get("ti_tenths"), 0, 1000)
            b = u.int_in(row.get("csi_tenths"), 0, 1000)
            if a is None or b is None:
                return u.inv(tid, "bad_package")
            ti_sum += a
            csi_sum += b
        if ti_sum == 0:
            tier = "White-I"
        elif ti_sum <= 10:
            tier = "Yellow-II"
        else:
            tier = "Yellow-III"
        ok_ti = ti_sum <= 500
        ok_csi = csi_sum <= 500
        return {"task_id": tid, "status": "valid", "ti_tenths": ti_sum, "csi_tenths": csi_sum, "label": tier, "ti_limit_ok": ok_ti, "csi_limit_ok": ok_csi, "compliant": bool(ok_ti and ok_csi)}

    def fn_check_cmr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        needed = []
        for key in ("sender", "carrier", "departure_date", "delivery_date", "border_date", "adr", "gross_kg", "axle_count"):
            if d.get(key) is None:
                needed.append(key)
        if needed:
            return u.need(tid, needed)
        if not isinstance(d.get("sender"), str):
            return u.inv(tid, "bad_sender")
        s = u.str_id(d.get("sender"), 80)
        if s is None:
            return u.inv(tid, "bad_sender")
        if not isinstance(d.get("carrier"), str):
            return u.inv(tid, "bad_carrier")
        c = u.str_id(d.get("carrier"), 80)
        if c is None:
            return u.inv(tid, "bad_carrier")
        for key in ("departure_date", "delivery_date", "border_date"):
            if not isinstance(d.get(key), str):
                return u.inv(tid, "bad_date")
        d0 = u.parse_date(d.get("departure_date"))
        d1 = u.parse_date(d.get("delivery_date"))
        db = u.parse_date(d.get("border_date"))
        if d0 is None or d1 is None or db is None:
            return u.inv(tid, "bad_date")
        if d0 > d1 or db < d0 or db > d1:
            return u.inv(tid, "bad_date_order")
        if not isinstance(d.get("adr"), bool):
            return u.inv(tid, "bad_adr")
        g = u.int_in(d.get("gross_kg"), 0, 60000)
        if g is None:
            return u.inv(tid, "bad_gross")
        ax = u.int_in(d.get("axle_count"), 1, 12)
        if ax is None:
            return u.inv(tid, "bad_axle")
        ax_ok = g <= ax * 10000
        gr_ok = g <= 44000
        return {"task_id": tid, "status": "valid", "sender": s, "carrier": c, "departure_date": d0.isoformat(), "delivery_date": d1.isoformat(), "border_date": db.isoformat(), "adr": d.get("adr"), "gross_kg": g, "axle_count": ax, "axle_limit_ok": ax_ok, "gross_limit_ok": gr_ok, "compliant": bool(ax_ok and gr_ok)}

    def fn_check_cmrt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("supplier_id") is None:
            return u.need(tid, ["supplier_id"])
        if not isinstance(d.get("supplier_id"), str):
            return u.inv(tid, "bad_supplier")
        sup = u.str_id(d.get("supplier_id"), 80)
        if sup is None:
            return u.inv(tid, "bad_supplier")
        if d.get("cmrt_csv") is not None:
            raw = d.get("cmrt_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("smelter_id", "metal", "country", "conformant", "active"), 50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            rows = parsed
            csv_mode = True
        elif d.get("smelters") is not None:
            rows = d.get("smelters")
            if not isinstance(rows, list):
                return u.inv(tid, "bad_smelters")
            csv_mode = False
        else:
            return u.need(tid, ["cmrt_csv", "smelters"])
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_smelters")
        count = 0
        cid_ok_count = 0
        good_count = 0
        metals = []
        no_ctry = []
        for row in rows:
            count += 1
            if csv_mode:
                if not isinstance(row, list) or len(row) != 5 or any(not isinstance(x, str) for x in row):
                    return u.inv(tid, "bad_row")
                sid_raw, met_raw, cty_raw, cf_raw, ac_raw = row
                cf = u.csv_bool(cf_raw)
                ac = u.csv_bool(ac_raw)
                if cf is None or ac is None:
                    return u.inv(tid, "bad_bool")
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                sid_raw = row.get("smelter_id")
                met_raw = row.get("metal")
                cty_raw = row.get("country")
                cf = row.get("conformant")
                ac = row.get("active")
                if not isinstance(sid_raw, str) or not isinstance(met_raw, str) or not isinstance(cty_raw, str):
                    return u.inv(tid, "bad_row")
                if not isinstance(cf, bool) or not isinstance(ac, bool):
                    return u.inv(tid, "bad_bool")
            sid = sid_raw.strip()
            met = met_raw.strip().lower()
            cty = cty_raw.strip().upper()
            if met not in ("tin", "tantalum", "tungsten", "gold"):
                return u.inv(tid, "bad_metal")
            if len(sid) != 9 or sid[:3] != "CID" or any(ch < "0" or ch > "9" for ch in sid[3:]):
                return u.inv(tid, "bad_cid")
            if met not in metals:
                metals.append(met)
            if cty == "" and met not in no_ctry:
                no_ctry.append(met)
            if cf and ac and cty != "":
                good_count += 1
            cid_ok_count += 1
        missing = [m for m in ("tin", "tantalum", "tungsten", "gold") if m not in metals]
        return {"task_id": tid, "status": "valid", "supplier_id": sup, "row_count": count, "valid_cid_count": cid_ok_count, "conformant_active_count": good_count, "missing_country_metals": sorted(no_ctry), "missing_3tg": sorted(missing), "rollup_pct": u.div_he(100 * good_count, count)}

    def fn_check_mkt(tid, d, u):
        from decimal import Decimal, localcontext, ROUND_HALF_EVEN
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("logger_id") is None:
            return u.need(tid, ["logger_id"])
        if not isinstance(d.get("logger_id"), str):
            return u.inv(tid, "bad_logger")
        log = u.str_id(d.get("logger_id"), 80)
        if log is None:
            return u.inv(tid, "bad_logger")
        if d.get("readings_csv") is not None:
            raw = d.get("readings_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed_raw = u.parse_csv(raw, ("minutes", "temp_c_centi"), 60)
            if parsed_raw is None:
                return u.inv(tid, "bad_csv")
            rows = parsed_raw
            csv_mode = True
        elif d.get("readings") is not None:
            rows = d.get("readings")
            if not isinstance(rows, list):
                return u.inv(tid, "bad_readings")
            csv_mode = False
        else:
            return u.need(tid, ["readings", "readings_csv"])
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 60:
            return u.inv(tid, "bad_readings")
        total_m = 0
        exc = 0
        vals = []
        for row in rows:
            if csv_mode:
                if not isinstance(row, list) or len(row) != 2 or not isinstance(row[0], str) or not isinstance(row[1], str):
                    return u.inv(tid, "bad_row")
                m = u.csv_int(row[0], 1, 100000)
                t = u.csv_int(row[1], -10000, 10000)
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                m = u.int_in(row.get("minutes"), 1, 100000)
                t = u.int_in(row.get("temp_c_centi"), -10000, 10000)
            if m is None or t is None:
                return u.inv(tid, "bad_reading")
            total_m += m
            if t < 200:
                exc += m * (200 - t)
            elif t > 800:
                exc += m * (t - 800)
            vals.append((m, t))
        with localcontext() as ctx:
            ctx.prec = 60
            ctx.rounding = ROUND_HALF_EVEN
            A = Decimal(10000)
            acc = Decimal(0)
            for m, t in vals:
                kelvin = Decimal(t + 27315) / Decimal(100)
                if kelvin <= 0:
                    return u.inv(tid, "bad_reading")
                acc += Decimal(m) * (-A / kelvin).exp()
            avg = acc / Decimal(total_m)
            if avg <= 0:
                return u.inv(tid, "bad_reading")
            k = (-A) / avg.ln()
            c = k - Decimal("273.15")
            c_centi = int((c * Decimal(100)).to_integral_value(rounding=ROUND_HALF_EVEN))
            k_milli = int((k * Decimal(1000)).to_integral_value(rounding=ROUND_HALF_EVEN))
        return {"task_id": tid, "status": "valid", "logger_id": log, "reading_count": len(vals), "total_minutes": total_m, "out_of_range_centi_degree_minutes": exc, "mkt_c_centi": c_centi, "mkt_k_milli": k_milli}

    CHECK_FNS = {
        "mfg-cif-110pct-marine-insure": fn_check_cif,
        "mfg-class7-ti-csi-overpack": fn_check_ti,
        "mfg-cmr-road-note-extract": fn_check_cmr,
        "mfg-cmrt-3tg-smelter-audit": fn_check_cmrt,
        "mfg-cold-chain-mkt-arrhenius": fn_check_mkt,
    }
    return CHECK_FNS


def _init_b1():
    def check_commodity(tid, d, u):
        part = u.str_id(d.get("part_id"))
        w = u.int_in(d.get("weight_g"), 1, 1000000)
        p0 = u.int_in(d.get("prior_idx"), 0, 1000000)
        p1 = u.int_in(d.get("curr_idx"), 0, 1000000)
        rec = u.int_in(d.get("rec_pct"), 0, 100)
        base = u.int_in(d.get("base_c"), 0, 1000000000)
        if part is None or w is None or p0 is None or p1 is None or rec is None or base is None:
            return u.inv(tid, "bad_val")
        delta = p1 - p0
        surcharge = u.div_he(delta * w * rec, 100000)
        if delta > 0:
            direction = "up"
        elif delta < 0:
            direction = "down"
        else:
            direction = "flat"
        return {
            "task_id": tid, "status": "valid", "part_id": part, "delta_idx": delta,
            "surcharge_c": surcharge, "new_price_c": base + surcharge, "direction": direction,
        }

    def check_crossdock(tid, d, u):
        po = u.str_id(d.get("po_id"))
        inb = u.int_in(d.get("inbound"), 0, 1000000)
        sa = u.int_in(d.get("store_a"), 0, 1000000)
        sb = u.int_in(d.get("store_b"), 0, 1000000)
        cap = u.int_in(d.get("cap_c"), 1, 1000000)
        if po is None or inb is None or sa is None or sb is None or cap is None:
            return u.inv(tid, "bad_val")
        a = min(cap, sa, inb)
        left = inb - a
        b = min(cap, sb, left)
        reserve = left - b
        return {
            "task_id": tid, "status": "valid", "po_id": po, "door_a": a, "door_b": b,
            "reserve": reserve, "unfilled": (sa - a) + (sb - b),
            "lane": "direct" if reserve == 0 else "split",
            "balanced": a + b + reserve == inb,
        }

    def check_croston(tid, d, u):
        from fractions import Fraction
        sku = u.str_id(d.get("sku"))
        ap = u.int_in(d.get("alpha_pct"), 1, 50)
        if sku is None or ap is None:
            return u.inv(tid, "bad_val")
        vals = []
        if "demands_csv" in d:
            rows = u.parse_csv(d.get("demands_csv"), ("demand",), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                v = u.csv_int(r[0], 0, 100000)
                if v is None:
                    return u.inv(tid, "bad_row")
                vals.append(v)
        else:
            raw = d.get("demands")
            if type(raw) is not list or not raw or len(raw) > 50:
                return u.inv(tid, "bad_val")
            for x in raw:
                v = u.int_in(x, 0, 100000)
                if v is None:
                    return u.inv(tid, "bad_val")
                vals.append(v)
        first = None
        for idx, qty in enumerate(vals):
            if qty > 0:
                first = idx
                break
        if first is None:
            return u.inv(tid, "no_demand")
        alpha = Fraction(ap, 100)
        z = Fraction(vals[first], 1)
        p = Fraction(first + 1, 1)
        prev = first
        for idx in range(first + 1, len(vals)):
            qty = vals[idx]
            if qty > 0:
                gap = idx - prev
                z = z * (1 - alpha) + alpha * qty
                p = p * (1 - alpha) + alpha * gap
                prev = idx
        sba = z * (Fraction(2, 1) - alpha) / (p * 2)
        return {
            "task_id": tid, "status": "valid", "sku": sku, "n_periods": len(vals),
            "z_milli": u.div_he(z.numerator * 1000, z.denominator),
            "p_milli": u.div_he(p.numerator * 1000, p.denominator),
            "sba_milli": u.div_he(sba.numerator * 1000, sba.denominator),
        }

    def check_broker(tid, d, u):
        entry = u.str_id(d.get("entry_id"))
        lines = u.int_in(d.get("lines"), 0, 100000)
        free = u.int_in(d.get("free"), 0, 100000)
        line_c = u.int_in(d.get("line_c"), 0, 1000000)
        bond_c = u.int_in(d.get("bond_c"), 0, 1000000)
        disb_c = u.int_in(d.get("disb_c"), 0, 1000000000)
        pct = u.int_in(d.get("pct"), 0, 100)
        cap_c = u.int_in(d.get("cap_c"), 0, 1000000000)
        inv_c = u.int_in(d.get("inv_c"), 0, 1000000000)
        if (entry is None or lines is None or free is None or line_c is None or bond_c is None
                or disb_c is None or pct is None or cap_c is None or inv_c is None):
            return u.inv(tid, "bad_val")
        over = max(0, lines - free)
        line_total = over * line_c
        raw_pct = u.div_he(disb_c * pct, 100)
        disb_fee = min(raw_pct, cap_c)
        expected = line_total + bond_c + disb_fee
        delta = inv_c - expected
        verdict = "ok" if delta == 0 else ("over" if delta > 0 else "under")
        return {
            "task_id": tid, "status": "valid", "entry_id": entry, "overage_lines": over,
            "line_fee_c": line_total, "bond_fee_c": bond_c, "disb_fee_c": disb_fee,
            "expected_c": expected, "delta_c": delta, "verdict": verdict,
        }

    def check_cycle(tid, d, u):
        warehouse = u.str_id(d.get("wh"))
        unit_tol = u.int_in(d.get("tol_units"), 0, 100000)
        cents_tol = u.int_in(d.get("tol_cents"), 0, 100000000)
        if warehouse is None or unit_tol is None or cents_tol is None:
            return u.inv(tid, "bad_val")
        entries = []
        if "counts_csv" in d:
            csv_rows = u.parse_csv(d.get("counts_csv"), ("sku", "book", "count", "cost_c"), 50)
            if csv_rows is None:
                return u.inv(tid, "bad_csv")
            for rec in csv_rows:
                item_id = u.str_id(rec[0])
                qty_book = u.csv_int(rec[1], 0, 1000000)
                qty_phys = u.csv_int(rec[2], 0, 1000000)
                unit_cost = u.csv_int(rec[3], 0, 100000000)
                if None in (item_id, qty_book, qty_phys, unit_cost):
                    return u.inv(tid, "bad_row")
                entries.append((item_id, qty_book, qty_phys, unit_cost))
        else:
            raw_list = d.get("counts")
            if type(raw_list) is not list or not (1 <= len(raw_list) <= 50):
                return u.inv(tid, "bad_val")
            expected_keys = frozenset(("sku", "book", "count", "cost_c"))
            for obj in raw_list:
                if type(obj) is not dict or obj.keys() != expected_keys:
                    return u.inv(tid, "bad_row")
                item_id = u.str_id(obj["sku"])
                qty_book = u.int_in(obj["book"], 0, 1000000)
                qty_phys = u.int_in(obj["count"], 0, 1000000)
                unit_cost = u.int_in(obj["cost_c"], 0, 100000000)
                if None in (item_id, qty_book, qty_phys, unit_cost):
                    return u.inv(tid, "bad_row")
                entries.append((item_id, qty_book, qty_phys, unit_cost))
        if not entries:
            return u.inv(tid, "bad_row")
        tallies = {"match": 0, "within": 0, "recount": 0}
        details = []
        total_delta_c = 0
        for item_id, qty_book, qty_phys, unit_cost in entries:
            qty_delta = qty_phys - qty_book
            val_delta = qty_delta * unit_cost
            total_delta_c += val_delta
            if qty_delta == 0:
                bucket = "match"
            elif abs(qty_delta) <= unit_tol and abs(val_delta) <= cents_tol:
                bucket = "within"
            else:
                bucket = "recount"
            tallies[bucket] += 1
            details.append({"sku": item_id, "diff": qty_delta, "cents": val_delta, "flag": bucket})
        return {
            "task_id": tid,
            "status": "valid",
            "wh": warehouse,
            "rows": len(entries),
            "net_cents": total_delta_c,
            "recount": tallies["recount"],
            "within": tallies["within"],
            "match": tallies["match"],
            "items": details,
        }

    CHECK_FNS = {
        "mfg-commodity-index-surcharge": check_commodity,
        "mfg-crossdock-inbound-match": check_crossdock,
        "mfg-croston-intermittent-calc": check_croston,
        "mfg-customs-broker-fee-audit": check_broker,
        "mfg-cycle-count-variance-audit": check_cycle,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_ppv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        keys = ("qty", "std_cost", "fx_price", "std_fx", "act_fx", "gl_total", "ap_total")
        absent = []
        for k in keys:
            if k not in d or d.get(k) is None or d.get(k) == "":
                absent.append(k)
        if absent:
            return u.need(tid, sorted(absent))
        nums = []
        for k in keys:
            nums.append(u.int_in(d.get(k), 0, 1000000000000))
        if any(x is None for x in nums):
            return u.inv(tid, "BAD_FIELD")
        q = nums[0]
        sc = nums[1]
        fp = nums[2]
        sfx = nums[3]
        afx = nums[4]
        gl = nums[5]
        ap = nums[6]
        if q < 1 or sfx < 1 or afx < 1:
            return u.inv(tid, "BAD_FIELD")
        if gl != q * sc:
            return u.inv(tid, "GL_MISMATCH")
        pvar = u.div_he(q * fp * sfx, 1000000) - gl
        fvar = u.div_he(q * fp * (afx - sfx), 1000000)
        if gl + pvar + fvar != ap:
            return u.inv(tid, "VARIANCE_MISMATCH")
        return {"task_id": tid, "status": "valid", "standard_total_cents": gl, "price_variance_cents": pvar, "fx_variance_cents": fvar, "total_variance_cents": pvar + fvar, "ap_total_cents": ap}

    def fn_check_reefer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "defrost_min" not in d or d.get("defrost_min") is None or d.get("defrost_min") == "":
            return u.need(tid, ["defrost_min"])
        dm = u.int_in(d.get("defrost_min"), 1, 120)
        if dm is None:
            return u.inv(tid, "BAD_FIELD")
        jok = "readings" in d and d.get("readings") is not None and d.get("readings") != ""
        cok = "readings_csv" in d and d.get("readings_csv") is not None and d.get("readings_csv") != ""
        if not jok and not cok:
            return u.need(tid, ["readings", "readings_csv"])
        data = []
        if jok:
            src = d.get("readings")
            if not isinstance(src, list) or len(src) < 1 or len(src) > 50:
                return u.inv(tid, "BAD_ROWS")
            for item in src:
                if not isinstance(item, dict):
                    return u.inv(tid, "BAD_ROWS")
                tv = u.int_in(item.get("t"), 0, 1440)
                spv = u.int_in(item.get("sp"), -60, 100)
                rav = u.int_in(item.get("ra"), -60, 100)
                suv = u.int_in(item.get("su"), -60, 100)
                dfv = item.get("def")
                dsv = u.int_in(item.get("diesel"), 0, 100)
                if tv is None or spv is None or rav is None or suv is None or dsv is None or not isinstance(dfv, bool):
                    return u.inv(tid, "BAD_ROWS")
                data.append((tv, spv, rav, suv, dfv, dsv))
        else:
            src = d.get("readings_csv")
            if not isinstance(src, str):
                return u.inv(tid, "BAD_ROWS")
            table = u.parse_csv(src, ("t", "sp", "ra", "su", "def", "diesel"), max_rows=50)
            if table is None or len(table) < 1 or len(table) > 50:
                return u.inv(tid, "BAD_ROWS")
            for item in table:
                if not isinstance(item, list) or len(item) != 6:
                    return u.inv(tid, "BAD_ROWS")
                tv = u.csv_int(item[0], 0, 1440)
                spv = u.csv_int(item[1], -60, 100)
                rav = u.csv_int(item[2], -60, 100)
                suv = u.csv_int(item[3], -60, 100)
                dfv = u.csv_bool(item[4])
                dsv = u.csv_int(item[5], 0, 100)
                if tv is None or spv is None or rav is None or suv is None or dsv is None or dfv is None:
                    return u.inv(tid, "BAD_ROWS")
                data.append((tv, spv, rav, suv, dfv, dsv))
        for i in range(1, len(data)):
            if data[i][0] <= data[i - 1][0]:
                return u.inv(tid, "BAD_ROWS")
        normal = []
        defcount = 0
        for row in data:
            if row[4]:
                defcount += 1
            else:
                normal.append(row)
        if len(normal) == 0:
            return u.inv(tid, "BAD_ROWS")
        maxdt = -1000
        bounds = True
        for row in normal:
            val = row[2] - row[3]
            if val > maxdt:
                maxdt = val
            if val < 0 or val > 15:
                bounds = False
        drift = False
        streak = 0
        for row in data:
            if row[4]:
                streak = 0
            elif row[2] - row[1] > 2 or row[1] - row[2] > 2:
                streak += 1
                if streak >= 2:
                    drift = True
            else:
                streak = 0
        baddef = False
        pos = 0
        while pos < len(data):
            if data[pos][4]:
                end = pos
                while end + 1 < len(data) and data[end + 1][4]:
                    end += 1
                if data[end][0] - data[pos][0] > dm:
                    baddef = True
                pos = end + 1
            else:
                pos += 1
        diesel_low = False
        for row in data:
            if row[5] < 20:
                diesel_low = True
        return {"task_id": tid, "status": "valid", "samples": len(data), "non_defrost_samples": len(normal), "defrost_samples": defcount, "max_delta_t_c": maxdt, "delta_t_in_bounds": bounds, "sustained_drift": drift, "abnormal_defrost": baddef, "low_diesel": diesel_low}

    def fn_check_rma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        keys = ("track", "scan", "total", "label", "pct", "ok", "refund")
        gone = []
        for k in keys:
            if k not in d or d.get(k) is None or d.get(k) == "":
                gone.append(k)
        if gone:
            return u.need(tid, sorted(gone))
        tr = u.str_id(d.get("track"))
        sc = u.str_id(d.get("scan"))
        tot = u.int_in(d.get("total"), 0, 1000000000000)
        lab = u.int_in(d.get("label"), 0, 1000000000000)
        pc = u.int_in(d.get("pct"), 0, 100)
        okv = d.get("ok")
        ref = u.int_in(d.get("refund"), 0, 1000000000000)
        if tr is None or sc is None or tot is None or lab is None or pc is None or ref is None or not isinstance(okv, bool):
            return u.inv(tid, "BAD_FIELD")
        if tr != sc:
            return u.inv(tid, "TRACKING_MISMATCH")
        rfee = u.div_he(tot * pc, 100)
        rnet = tot - rfee - lab if okv else 0
        if rnet < 0:
            return u.inv(tid, "NEGATIVE_REFUND")
        if rnet != ref:
            return u.inv(tid, "REFUND_MISMATCH")
        return {"task_id": tid, "status": "valid", "restock_fee_cents": rfee, "net_refund_cents": rnet}

    def fn_check_rtv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        keys = ("rec", "restock", "refurb", "scrap", "hold", "uc", "memo")
        missing = []
        for k in keys:
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        nums = []
        for k in keys:
            nums.append(u.int_in(d.get(k), 0, 1000000000000))
        if any(x is None for x in nums):
            return u.inv(tid, "BAD_FIELD")
        r0, r1, r2, r3, r4, r5, r6 = nums
        s = r1 + r2 + r3 + r4
        if s != r0:
            return u.inv(tid, "UNIT_MISMATCH")
        exp = (r2 + r3) * r5
        if exp != r6:
            return u.inv(tid, "CREDIT_MISMATCH")
        return {"task_id": tid, "status": "valid", "received_units": r0, "disposition_units": s, "expected_credit_cents": exp, "vendor_credit_cents": r6}

    def fn_check_safety(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        keys = ("z", "h")
        absent = []
        for k in keys:
            if k not in d or d.get(k) is None or d.get(k) == "":
                absent.append(k)
        if absent:
            return u.need(tid, sorted(absent))
        zv = u.int_in(d.get("z"), 1, 10000)
        hv = u.int_in(d.get("h"), 0, 1000000000000)
        if zv is None or hv is None:
            return u.inv(tid, "BAD_FIELD")
        jok = "sigmas" in d and d.get("sigmas") is not None and d.get("sigmas") != ""
        cok = "sigmas_csv" in d and d.get("sigmas_csv") is not None and d.get("sigmas_csv") != ""
        if not jok and not cok:
            return u.need(tid, ["sigmas", "sigmas_csv"])
        vals = []
        if jok:
            src = d.get("sigmas")
            if not isinstance(src, list) or len(src) < 1 or len(src) > 50:
                return u.inv(tid, "BAD_ROWS")
            for item in src:
                if not isinstance(item, dict):
                    return u.inv(tid, "BAD_ROWS")
                sv = u.int_in(item.get("s"), 0, 1000000)
                if sv is None:
                    return u.inv(tid, "BAD_ROWS")
                vals.append(sv)
        else:
            src = d.get("sigmas_csv")
            if not isinstance(src, str):
                return u.inv(tid, "BAD_ROWS")
            table = u.parse_csv(src, ("dc", "sigma"), max_rows=50)
            if table is None or len(table) < 1 or len(table) > 50:
                return u.inv(tid, "BAD_ROWS")
            for item in table:
                if not isinstance(item, list) or len(item) != 2:
                    return u.inv(tid, "BAD_ROWS")
                sv = u.csv_int(item[1], 0, 1000000)
                if sv is None:
                    return u.inv(tid, "BAD_ROWS")
                vals.append(sv)
        import math
        ss = 0
        for val in vals:
            ss += val * val
        sc = 1000000
        root = math.isqrt(ss * sc * sc)
        pooled = u.div_he(zv * root, 1000 * sc)
        summed = 0
        for val in vals:
            summed += u.div_he(zv * val, 1000)
        diff = summed - pooled
        save = diff * hv
        return {"task_id": tid, "status": "valid", "decentralized_units": summed, "centralized_units": pooled, "delta_units": diff, "savings_cents": save}

    CHECK_FNS = {
        "mfg-ppv-fx-variance-decomp": fn_check_ppv,
        "mfg-reefer-setpoint-return-air": fn_check_reefer,
        "mfg-rma-reverse-logistics-tie": fn_check_rma,
        "mfg-rtv-disposition-mass-tie": fn_check_rtv,
        "mfg-safety-stock-sqrt-pooling": fn_check_safety,
    }
    return CHECK_FNS


def _init_b3():
    def check_weight_distance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "record_id" not in d or d.get("record_id") is None:
            return u.need(tid, ["record_id"])
        if u.str_id(d.get("record_id"), 80) is None:
            return u.inv(tid, "bad_input")
        allowed_states = ("KY", "NY", "OR", "NM")
        parsed = []
        if d.get("legs_csv") is not None:
            raw = d.get("legs_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            grid = u.parse_csv(raw, ("state", "miles", "gvw", "laden"), 50)
            if grid is None:
                return u.inv(tid, "bad_input")
            for r in grid:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_input")
                state = r[0]
                if not isinstance(state, str) or state not in allowed_states:
                    return u.inv(tid, "bad_input")
                miles = u.csv_int(r[1], 0, 100000)
                gvw = u.csv_int(r[2], 1, 200000)
                laden = u.csv_bool(r[3])
                if miles is None or gvw is None or laden is None:
                    return u.inv(tid, "bad_input")
                parsed.append((state, miles, gvw, laden))
        elif d.get("legs") is not None:
            items = d.get("legs")
            if not isinstance(items, list) or len(items) > 50:
                return u.inv(tid, "bad_input")
            for obj in items:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_input")
                state = obj.get("state")
                if not isinstance(state, str) or state not in allowed_states:
                    return u.inv(tid, "bad_input")
                miles = u.int_in(obj.get("miles"), 0, 100000)
                gvw = u.int_in(obj.get("gvw"), 1, 200000)
                laden = obj.get("laden")
                if miles is None or gvw is None or not isinstance(laden, bool):
                    return u.inv(tid, "bad_input")
                parsed.append((state, miles, gvw, laden))
        else:
            return u.need(tid, ["legs", "legs_csv"])
        if not parsed:
            return u.inv(tid, "bad_input")
        table = {
            "KY": ((2, 4, 6, 8), (3, 6, 9, 12)),
            "NY": ((3, 5, 8, 11), (5, 8, 12, 18)),
            "OR": ((1, 2, 4, 6), (2, 4, 7, 10)),
            "NM": ((2, 3, 5, 7), (3, 5, 8, 12)),
        }
        total_miles = 0
        tax_cents = 0
        for idx, (state, miles, gvw, laden) in enumerate(parsed):
            tier = 0 if gvw <= 26000 else 1 if gvw <= 60000 else 2 if gvw <= 80000 else 3
            tax_cents += miles * table[state][1 if laden else 0][tier]
            total_miles += miles
        return {"task_id": tid, "status": "valid", "leg_count": len(parsed), "total_miles": total_miles, "tax_cents": tax_cents}

    def check_yard_dwell(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "record_id" not in d or d.get("record_id") is None:
            return u.need(tid, ["record_id"])
        if u.str_id(d.get("record_id"), 80) is None:
            return u.inv(tid, "bad_input")
        if d.get("moves") is None:
            return u.need(tid, ["moves"])
        moves = d.get("moves")
        if not isinstance(moves, list) or len(moves) == 0 or len(moves) > 100:
            return u.inv(tid, "bad_input")
        expected = {}
        for move in moves:
            if not isinstance(move, dict):
                return u.inv(tid, "bad_input")
            trailer = u.str_id(move.get("trailer"), 80)
            slot = u.str_id(move.get("slot"), 80)
            minutes = u.int_in(move.get("minutes"), 0, 100000)
            loaded = move.get("loaded")
            if trailer is None or slot is None or minutes is None or not isinstance(loaded, bool):
                return u.inv(tid, "bad_input")
            expected[trailer] = (slot, minutes, loaded)
        if d.get("yard") is None:
            return u.need(tid, ["yard"])
        yard = d.get("yard")
        if not isinstance(yard, list) or len(yard) > 100:
            return u.inv(tid, "bad_input")
        physical = {}
        seen_slots = {}
        for row in yard:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            slot = u.str_id(row.get("slot"), 80)
            trailer = u.str_id(row.get("trailer"), 80)
            if slot is None or trailer is None:
                return u.inv(tid, "bad_input")
            if slot in seen_slots or trailer in physical:
                return u.inv(tid, "bad_input")
            seen_slots[slot] = trailer
            physical[trailer] = slot
        ghost = sorted([k for k in expected.keys() if k not in physical])
        missing = sorted([k for k in physical.keys() if k not in expected])
        misplaced = sorted([k for k in expected.keys() if k in physical and physical[k] != expected[k][0]])
        loaded = [(k, expected[k][1]) for k in expected.keys() if expected[k][2] is True]
        loaded.sort(key=lambda z: (-z[1], z[0]))
        longest = [k for k, _ in loaded]
        return {
            "task_id": tid, "status": "valid", "ghost_count": len(ghost),
            "missing_count": len(missing), "misplaced_count": len(misplaced),
            "ghost_trailers": ghost, "missing_trailers": missing,
            "misplaced_trailers": misplaced, "longest_loaded": longest,
            "loaded_count": len(longest),
        }

    def check_zone_skip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "record_id" not in d or d.get("record_id") is None:
            return u.need(tid, ["record_id"])
        if u.str_id(d.get("record_id"), 80) is None:
            return u.inv(tid, "bad_input")
        if "linehaul_cents" not in d or d.get("linehaul_cents") is None:
            return u.need(tid, ["linehaul_cents"])
        linehaul = u.int_in(d.get("linehaul_cents"), 0, 100000000)
        if linehaul is None:
            return u.inv(tid, "bad_input")
        orders = []
        if d.get("orders_csv") is not None:
            raw = d.get("orders_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            grid = u.parse_csv(raw, ("zone", "weight_oz", "direct_cents"), 50)
            if grid is None:
                return u.inv(tid, "bad_input")
            for row in grid:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_input")
                zone = u.csv_int(row[0], 1, 8)
                wt = u.csv_int(row[1], 1, 1000)
                direct = u.csv_int(row[2], 0, 1000000)
                if zone is None or wt is None or direct is None:
                    return u.inv(tid, "bad_input")
                orders.append((zone, wt, direct))
        elif d.get("orders") is not None:
            items = d.get("orders")
            if not isinstance(items, list) or len(items) > 50:
                return u.inv(tid, "bad_input")
            for obj in items:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_input")
                zone = u.int_in(obj.get("zone"), 1, 8)
                wt = u.int_in(obj.get("weight_oz"), 1, 1000)
                direct = u.int_in(obj.get("direct_cents"), 0, 1000000)
                if zone is None or wt is None or direct is None:
                    return u.inv(tid, "bad_input")
                orders.append((zone, wt, direct))
        else:
            return u.need(tid, ["orders", "orders_csv"])
        if not orders:
            return u.inv(tid, "bad_input")
        direct_total = 0
        hub_total = 0
        for zone, wt, direct in orders:
            direct_total += direct
            if zone <= 4:
                hub_total += 350 + 9 * wt
            else:
                hub_total += 420 + 11 * wt
        zoneskip = linehaul + hub_total
        savings = direct_total - zoneskip
        return {
            "task_id": tid, "status": "valid", "order_count": len(orders),
            "direct_cents": direct_total, "hub_cents": hub_total,
            "zoneskip_cents": zoneskip, "savings_cents": savings,
            "profitable": savings > 0,
        }

    def check_pallet_load(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "record_id" not in d or d.get("record_id") is None:
            return u.need(tid, ["record_id"])
        if u.str_id(d.get("record_id"), 80) is None:
            return u.inv(tid, "bad_input")
        names = ("carton_l", "carton_w", "carton_h", "carton_g", "qty", "pallet_l",
                 "pallet_w", "max_h", "max_gross", "tare_g", "max_pallets")
        absent = [k for k in names if k not in d or d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cl = u.int_in(d.get("carton_l"), 1, 1000)
        cw = u.int_in(d.get("carton_w"), 1, 1000)
        ch = u.int_in(d.get("carton_h"), 1, 1000)
        cg = u.int_in(d.get("carton_g"), 1, 1000000)
        qty = u.int_in(d.get("qty"), 1, 100000)
        pl = u.int_in(d.get("pallet_l"), 1, 2000)
        pw = u.int_in(d.get("pallet_w"), 1, 2000)
        mh = u.int_in(d.get("max_h"), 1, 5000)
        mg = u.int_in(d.get("max_gross"), 1, 100000000)
        tg = u.int_in(d.get("tare_g"), 0, 10000000)
        mp = u.int_in(d.get("max_pallets"), 1, 100000)
        if cl is None or cw is None or ch is None or cg is None or qty is None or pl is None or pw is None or mh is None or mg is None or tg is None or mp is None:
            return u.inv(tid, "bad_input")
        a = (pl // cl) * (pw // cw)
        b = (pl // cw) * (pw // cl)
        per_layer = max(a, b)
        layers = mh // ch
        per_pallet = per_layer * layers
        if per_layer == 0 or layers == 0 or per_pallet == 0:
            return u.inv(tid, "bad_input")
        pallets = (qty + per_pallet - 1) // per_pallet
        total_weight = qty * cg + pallets * tg
        weight_ok = total_weight <= mg
        count_ok = pallets <= mp
        return {
            "task_id": tid, "status": "valid", "cartons_per_layer": per_layer,
            "max_layers": layers, "cartons_per_pallet": per_pallet,
            "pallet_count": pallets, "total_weight_g": total_weight,
            "weight_ok": weight_ok, "count_ok": count_ok,
            "plan_ok": weight_ok and count_ok,
        }

    def check_otif_score(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "record_id" not in d or d.get("record_id") is None:
            return u.need(tid, ["record_id"])
        if u.str_id(d.get("record_id"), 80) is None:
            return u.inv(tid, "bad_input")
        lines = []
        if d.get("lines_csv") is not None:
            raw = d.get("lines_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            grid = u.parse_csv(raw, ("po", "promised", "actual", "ordered", "received"), 50)
            if grid is None:
                return u.inv(tid, "bad_input")
            for r in grid:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_input")
                po = u.str_id(r[0], 80)
                promised = u.parse_date(r[1])
                actual = u.parse_date(r[2])
                ordered = u.csv_int(r[3], 0, 1000000)
                received = u.csv_int(r[4], 0, 1000000)
                if po is None or promised is None or actual is None or ordered is None or received is None:
                    return u.inv(tid, "bad_input")
                lines.append((po, promised, actual, ordered, received))
        elif d.get("lines") is not None:
            items = d.get("lines")
            if not isinstance(items, list) or len(items) > 50:
                return u.inv(tid, "bad_input")
            for obj in items:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_input")
                po = u.str_id(obj.get("po"), 80)
                promised = u.parse_date(obj.get("promised"))
                actual = u.parse_date(obj.get("actual"))
                ordered = u.int_in(obj.get("ordered"), 0, 1000000)
                received = u.int_in(obj.get("received"), 0, 1000000)
                if po is None or promised is None or actual is None or ordered is None or received is None:
                    return u.inv(tid, "bad_input")
                lines.append((po, promised, actual, ordered, received))
        else:
            return u.need(tid, ["lines", "lines_csv"])
        if not lines:
            return u.inv(tid, "bad_input")
        n = len(lines)
        ot = 0
        inf = 0
        both = 0
        late_n = 0
        late_sum = 0
        for po, promised, actual, ordered, received in lines:
            dlate = (actual - promised).days
            ontime = dlate <= 0
            infull = received >= ordered
            days = dlate if dlate > 0 else 0
            ot += 1 if ontime else 0
            inf += 1 if infull else 0
            both += 1 if (ontime and infull) else 0
            late_n += 1 if days > 0 else 0
            late_sum += days
        return {
            "task_id": tid, "status": "valid", "line_count": n,
            "on_time_count": ot, "in_full_count": inf,
            "otif_count": both, "otif_bps": u.div_he(both * 10000, n),
            "late_count": late_n, "total_days_late": late_sum,
            "avg_days_late_milli": u.div_he(late_sum * 1000, n),
        }

    CHECK_FNS = {
        "mfg-weight-distance-kyu-hut": check_weight_distance,
        "mfg-yard-trailer-dwell-reconcile": check_yard_dwell,
        "mfg-zone-skipping-hub-breakeven": check_zone_skip,
        "pallet-cube-load-calc": check_pallet_load,
        "supplier-otif-scorecard": check_otif_score,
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
