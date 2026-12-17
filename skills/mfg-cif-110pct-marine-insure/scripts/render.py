#!/usr/bin/env python3
"""Deterministic renderer for mfg-cif-110pct-marine-insure."""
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
    def fn_render_cif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("fob_cents", "freight_cents", "rate_bps") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        fob = u.int_in(d.get("fob_cents"), 0, 1000000000000)
        if fob is None:
            return u.inv(tid, "bad_fob")
        freight = u.int_in(d.get("freight_cents"), 0, 1000000000000)
        if freight is None:
            return u.inv(tid, "bad_freight")
        rate = u.int_in(d.get("rate_bps"), 1, 9000)
        if rate is None:
            return u.inv(tid, "bad_rate")
        den = 100000 - 11 * rate
        if den <= 0:
            return u.inv(tid, "bad_rate")
        base = fob + freight
        insured = u.div_he(11 * base * 10000, den)
        premium = u.div_he(insured * rate, 10000)
        return {"task_id": tid, "status": "valid", "fob_cents": fob, "freight_cents": freight, "rate_bps": rate, "insured_cents": insured, "premium_cents": premium, "cif_cents": base + premium}

    def fn_render_ti(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("packages") is None:
            return u.need(tid, ["packages"])
        pkgs = d.get("packages")
        if not isinstance(pkgs, list) or len(pkgs) < 1 or len(pkgs) > 50:
            return u.inv(tid, "bad_packages")
        total_ti = 0
        total_csi = 0
        for p in pkgs:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_package")
            ti = u.int_in(p.get("ti_tenths"), 0, 1000)
            csi = u.int_in(p.get("csi_tenths"), 0, 1000)
            if ti is None or csi is None:
                return u.inv(tid, "bad_package")
            total_ti += ti
            total_csi += csi
        label = "White-I" if total_ti == 0 else ("Yellow-II" if total_ti <= 10 else "Yellow-III")
        ti_ok = total_ti <= 500
        csi_ok = total_csi <= 500
        return {"task_id": tid, "status": "valid", "ti_tenths": total_ti, "csi_tenths": total_csi, "label": label, "ti_limit_ok": ti_ok, "csi_limit_ok": csi_ok, "compliant": bool(ti_ok and csi_ok)}

    def fn_render_cmr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("sender", "carrier", "departure_date", "delivery_date", "border_date", "adr", "gross_kg", "axle_count")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if not isinstance(d.get("sender"), str):
            return u.inv(tid, "bad_sender")
        sender = u.str_id(d.get("sender"), 80)
        if sender is None:
            return u.inv(tid, "bad_sender")
        if not isinstance(d.get("carrier"), str):
            return u.inv(tid, "bad_carrier")
        carrier = u.str_id(d.get("carrier"), 80)
        if carrier is None:
            return u.inv(tid, "bad_carrier")
        for key in ("departure_date", "delivery_date", "border_date"):
            if not isinstance(d.get(key), str):
                return u.inv(tid, "bad_date")
        dep = u.parse_date(d.get("departure_date"))
        dlv = u.parse_date(d.get("delivery_date"))
        brd = u.parse_date(d.get("border_date"))
        if dep is None or dlv is None or brd is None:
            return u.inv(tid, "bad_date")
        if dep > dlv or brd < dep or brd > dlv:
            return u.inv(tid, "bad_date_order")
        if not isinstance(d.get("adr"), bool):
            return u.inv(tid, "bad_adr")
        gross = u.int_in(d.get("gross_kg"), 0, 60000)
        if gross is None:
            return u.inv(tid, "bad_gross")
        axles = u.int_in(d.get("axle_count"), 1, 12)
        if axles is None:
            return u.inv(tid, "bad_axle")
        axle_ok = gross <= axles * 10000
        gross_ok = gross <= 44000
        return {"task_id": tid, "status": "valid", "sender": sender, "carrier": carrier, "departure_date": dep.isoformat(), "delivery_date": dlv.isoformat(), "border_date": brd.isoformat(), "adr": d.get("adr"), "gross_kg": gross, "axle_count": axles, "axle_limit_ok": axle_ok, "gross_limit_ok": gross_ok, "compliant": bool(axle_ok and gross_ok)}

    def fn_render_cmrt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("supplier_id") is None:
            return u.need(tid, ["supplier_id"])
        if not isinstance(d.get("supplier_id"), str):
            return u.inv(tid, "bad_supplier")
        supplier = u.str_id(d.get("supplier_id"), 80)
        if supplier is None:
            return u.inv(tid, "bad_supplier")
        if d.get("cmrt_csv") is not None:
            raw = d.get("cmrt_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("smelter_id", "metal", "country", "conformant", "active"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            is_csv = True
        elif d.get("smelters") is not None:
            rows = d.get("smelters")
            if not isinstance(rows, list):
                return u.inv(tid, "bad_smelters")
            is_csv = False
        else:
            return u.need(tid, ["cmrt_csv", "smelters"])
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_smelters")
        total = 0
        valid_cid = 0
        good = 0
        seen = []
        no_country = []
        for item in rows:
            total += 1
            if is_csv:
                if not isinstance(item, list) or len(item) != 5 or any(not isinstance(v, str) for v in item):
                    return u.inv(tid, "bad_row")
                sid = item[0].strip()
                metal = item[1].strip().lower()
                country = item[2].strip().upper()
                conf = u.csv_bool(item[3])
                active = u.csv_bool(item[4])
                if conf is None or active is None:
                    return u.inv(tid, "bad_bool")
            else:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                sid_v = item.get("smelter_id")
                met_v = item.get("metal")
                cty_v = item.get("country")
                conf_v = item.get("conformant")
                act_v = item.get("active")
                if not isinstance(sid_v, str) or not isinstance(met_v, str) or not isinstance(cty_v, str):
                    return u.inv(tid, "bad_row")
                if not isinstance(conf_v, bool) or not isinstance(act_v, bool):
                    return u.inv(tid, "bad_bool")
                sid = sid_v.strip()
                metal = met_v.strip().lower()
                country = cty_v.strip().upper()
                conf = conf_v
                active = act_v
            if metal not in ("tin", "tantalum", "tungsten", "gold"):
                return u.inv(tid, "bad_metal")
            if len(sid) != 9 or sid[:3] != "CID":
                return u.inv(tid, "bad_cid")
            for ch in sid[3:]:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_cid")
            if metal not in seen:
                seen.append(metal)
            if country == "" and metal not in no_country:
                no_country.append(metal)
            if conf and active and country != "":
                good += 1
            valid_cid += 1
        missing_3tg = [m for m in ("tin", "tantalum", "tungsten", "gold") if m not in seen]
        return {"task_id": tid, "status": "valid", "supplier_id": supplier, "row_count": total, "valid_cid_count": valid_cid, "conformant_active_count": good, "missing_country_metals": sorted(no_country), "missing_3tg": sorted(missing_3tg), "rollup_pct": u.div_he(100 * good, total)}

    def fn_render_mkt(tid, d, u):
        from decimal import Decimal, localcontext, ROUND_HALF_EVEN
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("logger_id") is None:
            return u.need(tid, ["logger_id"])
        if not isinstance(d.get("logger_id"), str):
            return u.inv(tid, "bad_logger")
        logger = u.str_id(d.get("logger_id"), 80)
        if logger is None:
            return u.inv(tid, "bad_logger")
        if d.get("readings_csv") is not None:
            raw = d.get("readings_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("minutes", "temp_c_centi"), 60)
            if rows is None:
                return u.inv(tid, "bad_csv")
            is_csv = True
        elif d.get("readings") is not None:
            rows = d.get("readings")
            if not isinstance(rows, list):
                return u.inv(tid, "bad_readings")
            is_csv = False
        else:
            return u.need(tid, ["readings", "readings_csv"])
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 60:
            return u.inv(tid, "bad_readings")
        total_minutes = 0
        excursion = 0
        parsed = []
        for item in rows:
            if is_csv:
                if not isinstance(item, list) or len(item) != 2 or not isinstance(item[0], str) or not isinstance(item[1], str):
                    return u.inv(tid, "bad_row")
                minutes = u.csv_int(item[0], 1, 100000)
                temp = u.csv_int(item[1], -10000, 10000)
            else:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                minutes = u.int_in(item.get("minutes"), 1, 100000)
                temp = u.int_in(item.get("temp_c_centi"), -10000, 10000)
            if minutes is None or temp is None:
                return u.inv(tid, "bad_reading")
            total_minutes += minutes
            if temp < 200:
                excursion += minutes * (200 - temp)
            elif temp > 800:
                excursion += minutes * (temp - 800)
            parsed.append((minutes, temp))
        with localcontext() as ctx:
            ctx.prec = 60
            ctx.rounding = ROUND_HALF_EVEN
            A = Decimal(10000)
            weighted = Decimal(0)
            for minutes, temp in parsed:
                tk = Decimal(temp + 27315) / Decimal(100)
                if tk <= 0:
                    return u.inv(tid, "bad_reading")
                weighted += Decimal(minutes) * (-A / tk).exp()
            mean = weighted / Decimal(total_minutes)
            if mean <= 0:
                return u.inv(tid, "bad_reading")
            mkt_k = (-A) / mean.ln()
            mkt_c = mkt_k - Decimal("273.15")
            mkt_c_centi = int((mkt_c * Decimal(100)).to_integral_value(rounding=ROUND_HALF_EVEN))
            mkt_k_milli = int((mkt_k * Decimal(1000)).to_integral_value(rounding=ROUND_HALF_EVEN))
        return {"task_id": tid, "status": "valid", "logger_id": logger, "reading_count": len(parsed), "total_minutes": total_minutes, "out_of_range_centi_degree_minutes": excursion, "mkt_c_centi": mkt_c_centi, "mkt_k_milli": mkt_k_milli}

    RENDER_FNS = {
        "mfg-cif-110pct-marine-insure": fn_render_cif,
        "mfg-class7-ti-csi-overpack": fn_render_ti,
        "mfg-cmr-road-note-extract": fn_render_cmr,
        "mfg-cmrt-3tg-smelter-audit": fn_render_cmrt,
        "mfg-cold-chain-mkt-arrhenius": fn_render_mkt,
    }
    return RENDER_FNS


def _init_b1():
    def render_commodity(tid, d, u):
        part = u.str_id(d.get("part_id"))
        w = u.int_in(d.get("weight_g"), 1, 1000000)
        p0 = u.int_in(d.get("prior_idx"), 0, 1000000)
        p1 = u.int_in(d.get("curr_idx"), 0, 1000000)
        rec = u.int_in(d.get("rec_pct"), 0, 100)
        base = u.int_in(d.get("base_c"), 0, 1000000000)
        if part is None or w is None or p0 is None or p1 is None or rec is None or base is None:
            return u.inv(tid, "bad_val")
        delta = p1 - p0
        sur = u.div_he(delta * w * rec, 100000)
        direction = "up" if delta > 0 else ("down" if delta < 0 else "flat")
        return {
            "task_id": tid, "status": "valid", "part_id": part, "delta_idx": delta,
            "surcharge_c": sur, "new_price_c": base + sur, "direction": direction,
        }

    def render_crossdock(tid, d, u):
        po = u.str_id(d.get("po_id"))
        inb = u.int_in(d.get("inbound"), 0, 1000000)
        sa = u.int_in(d.get("store_a"), 0, 1000000)
        sb = u.int_in(d.get("store_b"), 0, 1000000)
        cap = u.int_in(d.get("cap_c"), 1, 1000000)
        if po is None or inb is None or sa is None or sb is None or cap is None:
            return u.inv(tid, "bad_val")
        a = min(inb, sa, cap)
        rem = inb - a
        b = min(rem, sb, cap)
        reserve = rem - b
        unfilled = (sa - a) + (sb - b)
        return {
            "task_id": tid, "status": "valid", "po_id": po, "door_a": a, "door_b": b,
            "reserve": reserve, "unfilled": unfilled, "lane": "direct" if reserve == 0 else "split",
            "balanced": a + b + reserve == inb,
        }

    def render_croston(tid, d, u):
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
        i0 = -1
        for i in range(len(vals)):
            if vals[i] > 0:
                i0 = i
                break
        if i0 < 0:
            return u.inv(tid, "no_demand")
        alpha = Fraction(ap, 100)
        z = Fraction(vals[i0], 1)
        p = Fraction(i0 + 1, 1)
        last = i0
        for j in range(i0 + 1, len(vals)):
            if vals[j] > 0:
                gap = j - last
                z = z + alpha * (Fraction(vals[j], 1) - z)
                p = p + alpha * (Fraction(gap, 1) - p)
                last = j
        sba = z * (1 - alpha / 2) / p
        return {
            "task_id": tid, "status": "valid", "sku": sku, "n_periods": len(vals),
            "z_milli": u.div_he(z.numerator * 1000, z.denominator),
            "p_milli": u.div_he(p.numerator * 1000, p.denominator),
            "sba_milli": u.div_he(sba.numerator * 1000, sba.denominator),
        }

    def render_broker(tid, d, u):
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
        over = lines - free if lines > free else 0
        line_total = over * line_c
        pct_fee = u.div_he(disb_c * pct, 100)
        disb_fee = pct_fee if pct_fee < cap_c else cap_c
        expected = line_total + bond_c + disb_fee
        delta = inv_c - expected
        verdict = "ok" if delta == 0 else ("over" if delta > 0 else "under")
        return {
            "task_id": tid, "status": "valid", "entry_id": entry, "overage_lines": over,
            "line_fee_c": line_total, "bond_fee_c": bond_c, "disb_fee_c": disb_fee,
            "expected_c": expected, "delta_c": delta, "verdict": verdict,
        }

    def render_cycle(tid, d, u):
        wh = u.str_id(d.get("wh"))
        tu = u.int_in(d.get("tol_units"), 0, 100000)
        tc = u.int_in(d.get("tol_cents"), 0, 100000000)
        if wh is None or tu is None or tc is None:
            return u.inv(tid, "bad_val")
        rows = []
        if "counts_csv" in d:
            parsed = u.parse_csv(d.get("counts_csv"), ("sku", "book", "count", "cost_c"), 50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                sku = u.str_id(r[0])
                bk = u.csv_int(r[1], 0, 1000000)
                ct = u.csv_int(r[2], 0, 1000000)
                cu = u.csv_int(r[3], 0, 100000000)
                if sku is None or bk is None or ct is None or cu is None:
                    return u.inv(tid, "bad_row")
                rows.append((sku, bk, ct, cu))
        else:
            raw = d.get("counts")
            if type(raw) is not list or not raw or len(raw) > 50:
                return u.inv(tid, "bad_val")
            for it in raw:
                if type(it) is not dict or set(it.keys()) != {"sku", "book", "count", "cost_c"}:
                    return u.inv(tid, "bad_row")
                sku = u.str_id(it.get("sku"))
                bk = u.int_in(it.get("book"), 0, 1000000)
                ct = u.int_in(it.get("count"), 0, 1000000)
                cu = u.int_in(it.get("cost_c"), 0, 100000000)
                if sku is None or bk is None or ct is None or cu is None:
                    return u.inv(tid, "bad_row")
                rows.append((sku, bk, ct, cu))
        if not rows:
            return u.inv(tid, "bad_row")
        net = 0
        recount = 0
        within = 0
        match = 0
        items = []
        for sku, bk, ct, cu in rows:
            diff = ct - bk
            dc = diff * cu
            net += dc
            if diff == 0:
                flag = "match"
                match += 1
            elif abs(diff) <= tu and abs(dc) <= tc:
                flag = "within"
                within += 1
            else:
                flag = "recount"
                recount += 1
            items.append({"sku": sku, "diff": diff, "cents": dc, "flag": flag})
        return {
            "task_id": tid, "status": "valid", "wh": wh, "rows": len(rows),
            "net_cents": net, "recount": recount, "within": within, "match": match,
            "items": items,
        }

    RENDER_FNS = {
        "mfg-commodity-index-surcharge": render_commodity,
        "mfg-crossdock-inbound-match": render_crossdock,
        "mfg-croston-intermittent-calc": render_croston,
        "mfg-customs-broker-fee-audit": render_broker,
        "mfg-cycle-count-variance-audit": render_cycle,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_ppv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("qty", "std_cost", "fx_price", "std_fx", "act_fx", "gl_total", "ap_total")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, sorted(miss))
        v = [u.int_in(d.get(k), 0, 1000000000000) for k in req]
        if any(x is None for x in v):
            return u.inv(tid, "BAD_FIELD")
        qty, std_cost, fx_price, std_fx, act_fx, gl_total, ap_total = v
        if qty < 1 or std_fx < 1 or act_fx < 1:
            return u.inv(tid, "BAD_FIELD")
        if gl_total != qty * std_cost:
            return u.inv(tid, "GL_MISMATCH")
        pv = u.div_he(qty * fx_price * std_fx, 1000000) - gl_total
        fv = u.div_he(qty * fx_price * (act_fx - std_fx), 1000000)
        if gl_total + pv + fv != ap_total:
            return u.inv(tid, "VARIANCE_MISMATCH")
        return {"task_id": tid, "status": "valid", "standard_total_cents": gl_total, "price_variance_cents": pv, "fx_variance_cents": fv, "total_variance_cents": pv + fv, "ap_total_cents": ap_total}

    def fn_render_reefer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "defrost_min" not in d or d.get("defrost_min") is None or d.get("defrost_min") == "":
            return u.need(tid, ["defrost_min"])
        dmin = u.int_in(d.get("defrost_min"), 1, 120)
        if dmin is None:
            return u.inv(tid, "BAD_FIELD")
        has_j = "readings" in d and d.get("readings") is not None and d.get("readings") != ""
        has_c = "readings_csv" in d and d.get("readings_csv") is not None and d.get("readings_csv") != ""
        if not has_j and not has_c:
            return u.need(tid, ["readings", "readings_csv"])
        rows = []
        if has_j:
            raw = d.get("readings")
            if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "BAD_ROWS")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "BAD_ROWS")
                t = u.int_in(r.get("t"), 0, 1440)
                sp = u.int_in(r.get("sp"), -60, 100)
                ra = u.int_in(r.get("ra"), -60, 100)
                su = u.int_in(r.get("su"), -60, 100)
                dv = r.get("def")
                diesel = u.int_in(r.get("diesel"), 0, 100)
                if t is None or sp is None or ra is None or su is None or diesel is None or not isinstance(dv, bool):
                    return u.inv(tid, "BAD_ROWS")
                rows.append((t, sp, ra, su, dv, diesel))
        else:
            raw = d.get("readings_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_ROWS")
            parsed = u.parse_csv(raw, ("t", "sp", "ra", "su", "def", "diesel"), max_rows=50)
            if parsed is None or len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "BAD_ROWS")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 6:
                    return u.inv(tid, "BAD_ROWS")
                t = u.csv_int(r[0], 0, 1440)
                sp = u.csv_int(r[1], -60, 100)
                ra = u.csv_int(r[2], -60, 100)
                su = u.csv_int(r[3], -60, 100)
                dv = u.csv_bool(r[4])
                diesel = u.csv_int(r[5], 0, 100)
                if t is None or sp is None or ra is None or su is None or diesel is None or dv is None:
                    return u.inv(tid, "BAD_ROWS")
                rows.append((t, sp, ra, su, dv, diesel))
        for i in range(1, len(rows)):
            if rows[i][0] <= rows[i - 1][0]:
                return u.inv(tid, "BAD_ROWS")
        nd = []
        dsamples = 0
        for r in rows:
            if r[4]:
                dsamples += 1
            else:
                nd.append(r)
        if len(nd) == 0:
            return u.inv(tid, "BAD_ROWS")
        max_dt = -1000
        dt_ok = True
        for r in nd:
            dt = r[2] - r[3]
            if dt > max_dt:
                max_dt = dt
            if dt < 0 or dt > 15:
                dt_ok = False
        sustained = False
        run = 0
        for r in rows:
            if r[4]:
                run = 0
            elif abs(r[2] - r[1]) > 2:
                run += 1
                if run >= 2:
                    sustained = True
            else:
                run = 0
        abnormal = False
        i = 0
        while i < len(rows):
            if rows[i][4]:
                j = i
                while j + 1 < len(rows) and rows[j + 1][4]:
                    j += 1
                if rows[j][0] - rows[i][0] > dmin:
                    abnormal = True
                i = j + 1
            else:
                i += 1
        low = False
        for r in rows:
            if r[5] < 20:
                low = True
        return {"task_id": tid, "status": "valid", "samples": len(rows), "non_defrost_samples": len(nd), "defrost_samples": dsamples, "max_delta_t_c": max_dt, "delta_t_in_bounds": dt_ok, "sustained_drift": sustained, "abnormal_defrost": abnormal, "low_diesel": low}

    def fn_render_rma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("track", "scan", "total", "label", "pct", "ok", "refund")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, sorted(miss))
        track = u.str_id(d.get("track"))
        scan = u.str_id(d.get("scan"))
        total = u.int_in(d.get("total"), 0, 1000000000000)
        label = u.int_in(d.get("label"), 0, 1000000000000)
        pct = u.int_in(d.get("pct"), 0, 100)
        ok = d.get("ok")
        refund = u.int_in(d.get("refund"), 0, 1000000000000)
        if track is None or scan is None or total is None or label is None or pct is None or refund is None or not isinstance(ok, bool):
            return u.inv(tid, "BAD_FIELD")
        if track != scan:
            return u.inv(tid, "TRACKING_MISMATCH")
        fee = u.div_he(total * pct, 100)
        net = total - fee - label if ok else 0
        if net < 0:
            return u.inv(tid, "NEGATIVE_REFUND")
        if net != refund:
            return u.inv(tid, "REFUND_MISMATCH")
        return {"task_id": tid, "status": "valid", "restock_fee_cents": fee, "net_refund_cents": net}

    def fn_render_rtv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("rec", "restock", "refurb", "scrap", "hold", "uc", "memo")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, sorted(miss))
        v = [u.int_in(d.get(k), 0, 1000000000000) for k in req]
        if any(x is None for x in v):
            return u.inv(tid, "BAD_FIELD")
        rec, restock, refurb, scrap, hold, uc, memo = v
        total = restock + refurb + scrap + hold
        if total != rec:
            return u.inv(tid, "UNIT_MISMATCH")
        expected = (refurb + scrap) * uc
        if expected != memo:
            return u.inv(tid, "CREDIT_MISMATCH")
        return {"task_id": tid, "status": "valid", "received_units": rec, "disposition_units": total, "expected_credit_cents": expected, "vendor_credit_cents": memo}

    def fn_render_safety(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("z", "h")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, sorted(miss))
        z = u.int_in(d.get("z"), 1, 10000)
        h = u.int_in(d.get("h"), 0, 1000000000000)
        if z is None or h is None:
            return u.inv(tid, "BAD_FIELD")
        has_j = "sigmas" in d and d.get("sigmas") is not None and d.get("sigmas") != ""
        has_c = "sigmas_csv" in d and d.get("sigmas_csv") is not None and d.get("sigmas_csv") != ""
        if not has_j and not has_c:
            return u.need(tid, ["sigmas", "sigmas_csv"])
        sigmas = []
        if has_j:
            raw = d.get("sigmas")
            if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "BAD_ROWS")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "BAD_ROWS")
                s = u.int_in(r.get("s"), 0, 1000000)
                if s is None:
                    return u.inv(tid, "BAD_ROWS")
                sigmas.append(s)
        else:
            raw = d.get("sigmas_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_ROWS")
            parsed = u.parse_csv(raw, ("dc", "sigma"), max_rows=50)
            if parsed is None or len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "BAD_ROWS")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "BAD_ROWS")
                s = u.csv_int(r[1], 0, 1000000)
                if s is None:
                    return u.inv(tid, "BAD_ROWS")
                sigmas.append(s)
        import math
        sum_sq = 0
        for s in sigmas:
            sum_sq += s * s
        scale = 1000000
        root_scaled = math.isqrt(sum_sq * scale * scale)
        central = u.div_he(z * root_scaled, 1000 * scale)
        decent = 0
        for s in sigmas:
            decent += u.div_he(z * s, 1000)
        delta = decent - central
        savings = delta * h
        return {"task_id": tid, "status": "valid", "decentralized_units": decent, "centralized_units": central, "delta_units": delta, "savings_cents": savings}

    RENDER_FNS = {
        "mfg-ppv-fx-variance-decomp": fn_render_ppv,
        "mfg-reefer-setpoint-return-air": fn_render_reefer,
        "mfg-rma-reverse-logistics-tie": fn_render_rma,
        "mfg-rtv-disposition-mass-tie": fn_render_rtv,
        "mfg-safety-stock-sqrt-pooling": fn_render_safety,
    }
    return RENDER_FNS


def _init_b3():
    def render_weight_distance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "record_id" not in d or d.get("record_id") is None:
            return u.need(tid, ["record_id"])
        if u.str_id(d.get("record_id"), 80) is None:
            return u.inv(tid, "bad_input")
        states = ("KY", "NY", "OR", "NM")
        legs = []
        if d.get("legs_csv") is not None:
            raw = d.get("legs_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("state", "miles", "gvw", "laden"), 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                st = row[0]
                if not isinstance(st, str) or st not in states:
                    return u.inv(tid, "bad_input")
                mi = u.csv_int(row[1], 0, 100000)
                gv = u.csv_int(row[2], 1, 200000)
                ld = u.csv_bool(row[3])
                if mi is None or gv is None or ld is None:
                    return u.inv(tid, "bad_input")
                legs.append((st, mi, gv, ld))
        elif d.get("legs") is not None:
            src = d.get("legs")
            if not isinstance(src, list) or len(src) > 50:
                return u.inv(tid, "bad_input")
            for it in src:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                st = it.get("state")
                if not isinstance(st, str) or st not in states:
                    return u.inv(tid, "bad_input")
                mi = u.int_in(it.get("miles"), 0, 100000)
                gv = u.int_in(it.get("gvw"), 1, 200000)
                ld = it.get("laden")
                if mi is None or gv is None or not isinstance(ld, bool):
                    return u.inv(tid, "bad_input")
                legs.append((st, mi, gv, ld))
        else:
            return u.need(tid, ["legs", "legs_csv"])
        if not legs:
            return u.inv(tid, "bad_input")
        rates = {
            "KY": ((2, 4, 6, 8), (3, 6, 9, 12)),
            "NY": ((3, 5, 8, 11), (5, 8, 12, 18)),
            "OR": ((1, 2, 4, 6), (2, 4, 7, 10)),
            "NM": ((2, 3, 5, 7), (3, 5, 8, 12)),
        }
        miles_total = 0
        tax = 0
        for st, mi, gv, ld in legs:
            tier = 0 if gv <= 26000 else 1 if gv <= 60000 else 2 if gv <= 80000 else 3
            rate = rates[st][1][tier] if ld else rates[st][0][tier]
            miles_total += mi
            tax += mi * rate
        return {"task_id": tid, "status": "valid", "leg_count": len(legs), "total_miles": miles_total, "tax_cents": tax}

    def render_yard_dwell(tid, d, u):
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
        for it in moves:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            tr = u.str_id(it.get("trailer"), 80)
            sl = u.str_id(it.get("slot"), 80)
            mins = u.int_in(it.get("minutes"), 0, 100000)
            loaded = it.get("loaded")
            if tr is None or sl is None or mins is None or not isinstance(loaded, bool):
                return u.inv(tid, "bad_input")
            expected[tr] = (sl, mins, loaded)
        if d.get("yard") is None:
            return u.need(tid, ["yard"])
        yard = d.get("yard")
        if not isinstance(yard, list) or len(yard) > 100:
            return u.inv(tid, "bad_input")
        physical = {}
        slots = {}
        for it in yard:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            sl = u.str_id(it.get("slot"), 80)
            tr = u.str_id(it.get("trailer"), 80)
            if sl is None or tr is None:
                return u.inv(tid, "bad_input")
            if sl in slots or tr in physical:
                return u.inv(tid, "bad_input")
            slots[sl] = tr
            physical[tr] = sl
        ghosts = sorted([t for t in expected if t not in physical])
        missing = sorted([t for t in physical if t not in expected])
        misplaced = sorted([t for t in expected if t in physical and expected[t][0] != physical[t]])
        loaded_rows = [(t, expected[t][1]) for t in expected if expected[t][2]]
        loaded_rows.sort(key=lambda p: (-p[1], p[0]))
        longest = [t for t, m in loaded_rows]
        return {
            "task_id": tid, "status": "valid", "ghost_count": len(ghosts),
            "missing_count": len(missing), "misplaced_count": len(misplaced),
            "ghost_trailers": ghosts, "missing_trailers": missing,
            "misplaced_trailers": misplaced, "longest_loaded": longest,
            "loaded_count": len(longest),
        }

    def render_zone_skip(tid, d, u):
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
            rows = u.parse_csv(raw, ("zone", "weight_oz", "direct_cents"), 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_input")
                zone = u.csv_int(row[0], 1, 8)
                wt = u.csv_int(row[1], 1, 1000)
                direct = u.csv_int(row[2], 0, 1000000)
                if zone is None or wt is None or direct is None:
                    return u.inv(tid, "bad_input")
                orders.append((zone, wt, direct))
        elif d.get("orders") is not None:
            src = d.get("orders")
            if not isinstance(src, list) or len(src) > 50:
                return u.inv(tid, "bad_input")
            for it in src:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                zone = u.int_in(it.get("zone"), 1, 8)
                wt = u.int_in(it.get("weight_oz"), 1, 1000)
                direct = u.int_in(it.get("direct_cents"), 0, 1000000)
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
            hub_total += (350 + 9 * wt) if zone <= 4 else (420 + 11 * wt)
        zoneskip = linehaul + hub_total
        savings = direct_total - zoneskip
        return {
            "task_id": tid, "status": "valid", "order_count": len(orders),
            "direct_cents": direct_total, "hub_cents": hub_total,
            "zoneskip_cents": zoneskip, "savings_cents": savings,
            "profitable": savings > 0,
        }

    def render_pallet_load(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "record_id" not in d or d.get("record_id") is None:
            return u.need(tid, ["record_id"])
        if u.str_id(d.get("record_id"), 80) is None:
            return u.inv(tid, "bad_input")
        names = ("carton_l", "carton_w", "carton_h", "carton_g", "qty", "pallet_l",
                 "pallet_w", "max_h", "max_gross", "tare_g", "max_pallets")
        missing = [k for k in names if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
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
        if None in (cl, cw, ch, cg, qty, pl, pw, mh, mg, tg, mp):
            return u.inv(tid, "bad_input")
        straight = (pl // cl) * (pw // cw)
        rotated = (pl // cw) * (pw // cl)
        per_layer = straight if straight >= rotated else rotated
        layers = mh // ch
        per_pallet = per_layer * layers
        if per_layer <= 0 or layers <= 0 or per_pallet <= 0:
            return u.inv(tid, "bad_input")
        pallets = (qty + per_pallet - 1) // per_pallet
        total_weight = pallets * tg + qty * cg
        weight_ok = total_weight <= mg
        count_ok = pallets <= mp
        return {
            "task_id": tid, "status": "valid", "cartons_per_layer": per_layer,
            "max_layers": layers, "cartons_per_pallet": per_pallet,
            "pallet_count": pallets, "total_weight_g": total_weight,
            "weight_ok": weight_ok, "count_ok": count_ok,
            "plan_ok": weight_ok and count_ok,
        }

    def render_otif_score(tid, d, u):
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
            rows = u.parse_csv(raw, ("po", "promised", "actual", "ordered", "received"), 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                po = u.str_id(row[0], 80)
                promised = u.parse_date(row[1])
                actual = u.parse_date(row[2])
                ordered = u.csv_int(row[3], 0, 1000000)
                received = u.csv_int(row[4], 0, 1000000)
                if po is None or promised is None or actual is None or ordered is None or received is None:
                    return u.inv(tid, "bad_input")
                lines.append((po, promised, actual, ordered, received))
        elif d.get("lines") is not None:
            src = d.get("lines")
            if not isinstance(src, list) or len(src) > 50:
                return u.inv(tid, "bad_input")
            for it in src:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                po = u.str_id(it.get("po"), 80)
                promised = u.parse_date(it.get("promised"))
                actual = u.parse_date(it.get("actual"))
                ordered = u.int_in(it.get("ordered"), 0, 1000000)
                received = u.int_in(it.get("received"), 0, 1000000)
                if po is None or promised is None or actual is None or ordered is None or received is None:
                    return u.inv(tid, "bad_input")
                lines.append((po, promised, actual, ordered, received))
        else:
            return u.need(tid, ["lines", "lines_csv"])
        if not lines:
            return u.inv(tid, "bad_input")
        n = len(lines)
        on_time = 0
        in_full = 0
        otif = 0
        late_count = 0
        total_late = 0
        for po, promised, actual, ordered, received in lines:
            delta = (actual - promised).days
            is_ot = delta <= 0
            is_if = received >= ordered
            days_late = delta if delta > 0 else 0
            if is_ot:
                on_time += 1
            if is_if:
                in_full += 1
            if is_ot and is_if:
                otif += 1
            if days_late > 0:
                late_count += 1
            total_late += days_late
        return {
            "task_id": tid, "status": "valid", "line_count": n,
            "on_time_count": on_time, "in_full_count": in_full,
            "otif_count": otif, "otif_bps": u.div_he(otif * 10000, n),
            "late_count": late_count, "total_days_late": total_late,
            "avg_days_late_milli": u.div_he(total_late * 1000, n),
        }

    RENDER_FNS = {
        "mfg-weight-distance-kyu-hut": render_weight_distance,
        "mfg-yard-trailer-dwell-reconcile": render_yard_dwell,
        "mfg-zone-skipping-hub-breakeven": render_zone_skip,
        "pallet-cube-load-calc": render_pallet_load,
        "supplier-otif-scorecard": render_otif_score,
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
