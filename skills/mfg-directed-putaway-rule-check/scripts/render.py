#!/usr/bin/env python3
"""Deterministic renderer for mfg-directed-putaway-rule-check."""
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
  "mfg-directed-putaway-rule-check": "mfg-directed-putaway-rule-check",
  "mfg-drayage-chassis-accessorial": "mfg-drayage-chassis-accessorial",
  "mfg-dry-ice-un1845-air-cap": "mfg-dry-ice-un1845-air-cap",
  "mfg-dscsa-t3-pharma-audit": "mfg-dscsa-t3-pharma-audit",
  "mfg-dual-plant-tariff-scenario": "mfg-dual-plant-tariff-scenario",
  "mfg-edi-940-945-ship-reconcile": "mfg-edi-940-945-ship-reconcile",
  "mfg-edi-943-944-transfer-audit": "mfg-edi-943-944-transfer-audit",
  "mfg-edi-990-tender-response": "mfg-edi-990-tender-response",
  "mfg-edi-997-func-ack-audit": "mfg-edi-997-func-ack-audit",
  "mfg-edifact-codeco-gate-audit": "mfg-edifact-codeco-gate-audit",
  "mfg-edifact-desadv-invoic-tie": "mfg-edifact-desadv-invoic-tie",
  "mfg-eol-ltb-bridge-buy-calc": "mfg-eol-ltb-bridge-buy-calc",
  "mfg-epcis-20-trace-chain-qa": "mfg-epcis-20-trace-chain-qa",
  "mfg-erg-isolation-distance-map": "mfg-erg-isolation-distance-map",
  "mfg-eu-cbam-embedded-carbon": "mfg-eu-cbam-embedded-carbon",
  "mfg-eur1-hs-tariff-shift-check": "mfg-eur1-hs-tariff-shift-check",
  "mfg-ev-van-lastmile-range-plan": "mfg-ev-van-lastmile-range-plan",
  "mfg-fefo-lot-pick-allocation": "mfg-fefo-lot-pick-allocation",
  "mfg-fillrate-type2-service-calc": "mfg-fillrate-type2-service-calc",
  "mfg-fleet-deadhead-rpm-rollup": "mfg-fleet-deadhead-rpm-rollup"
}
REQ_FIELDS = {
  "mfg-directed-putaway-rule-check": [
    "rows"
  ],
  "mfg-drayage-chassis-accessorial": [
    "billed",
    "logged",
    "prepull",
    "lines",
    "total"
  ],
  "mfg-dry-ice-un1845-air-cap": [
    "awb",
    "packages",
    "pkg_max_kg",
    "belly_cap_kg"
  ],
  "mfg-dscsa-t3-pharma-audit": [
    "ndc",
    "lot",
    "expiry",
    "ti",
    "th",
    "ts",
    "chain"
  ],
  "mfg-dual-plant-tariff-scenario": [
    "wacc_bp",
    "quotes"
  ],
  "mfg-edi-940-945-ship-reconcile": [
    "ordered",
    "shipped",
    "bol",
    "auth_bols"
  ],
  "mfg-edi-943-944-transfer-audit": [
    "shipped",
    "received",
    "damaged"
  ],
  "mfg-edi-990-tender-response": [
    "tendered",
    "responses",
    "sla_min"
  ],
  "mfg-edi-997-func-ack-audit": [
    "outbound",
    "acks",
    "now_min"
  ],
  "mfg-edifact-codeco-gate-audit": [
    "events"
  ],
  "mfg-edifact-desadv-invoic-tie": [
    "segments",
    "unit_price_cents"
  ],
  "mfg-eol-ltb-bridge-buy-calc": [
    "forecast",
    "redesign_year",
    "stock_qty",
    "open_po_qty",
    "scrap_pct"
  ],
  "mfg-epcis-20-trace-chain-qa": [
    "times",
    "biz",
    "fac",
    "epc",
    "parent"
  ],
  "mfg-erg-isolation-distance-map": [
    "un",
    "spill",
    "time"
  ],
  "mfg-eu-cbam-embedded-carbon": [
    "quarter"
  ],
  "mfg-eur1-hs-tariff-shift-check": [
    "finished_hs",
    "shift_digits",
    "max_non_orig_pct",
    "components"
  ],
  "mfg-ev-van-lastmile-range-plan": [
    "stops",
    "cube_cap",
    "battery_wh",
    "wh_per_mi",
    "soc_start_pct",
    "temp_c"
  ],
  "mfg-fefo-lot-pick-allocation": [
    "as_of",
    "orders",
    "lots"
  ],
  "mfg-fillrate-type2-service-calc": [
    "sku",
    "mu",
    "sigma",
    "qty",
    "safety_stock"
  ],
  "mfg-fleet-deadhead-rpm-rollup": [
    "trips"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-directed-putaway-rule-check": [
    "rows"
  ],
  "mfg-drayage-chassis-accessorial": [
    "billed",
    "lines",
    "logged",
    "prepull",
    "total"
  ],
  "mfg-dry-ice-un1845-air-cap": [
    "awb",
    "belly_cap_kg",
    "packages",
    "pkg_max_kg"
  ],
  "mfg-dscsa-t3-pharma-audit": [
    "chain",
    "expiry",
    "lot",
    "ndc",
    "th",
    "ti",
    "ts"
  ],
  "mfg-dual-plant-tariff-scenario": [
    "quotes",
    "quotes_csv",
    "wacc_bp"
  ],
  "mfg-edi-940-945-ship-reconcile": [
    "auth_bols",
    "bol",
    "ordered",
    "shipped"
  ],
  "mfg-edi-943-944-transfer-audit": [
    "damaged",
    "received",
    "shipped"
  ],
  "mfg-edi-990-tender-response": [
    "responses",
    "sla_min",
    "tendered"
  ],
  "mfg-edi-997-func-ack-audit": [
    "acks",
    "now_min",
    "outbound"
  ],
  "mfg-edifact-codeco-gate-audit": [
    "events"
  ],
  "mfg-edifact-desadv-invoic-tie": [
    "release",
    "segments",
    "unit_price_cents"
  ],
  "mfg-eol-ltb-bridge-buy-calc": [
    "forecast",
    "open_po_qty",
    "redesign_year",
    "scrap_pct",
    "stock_qty"
  ],
  "mfg-epcis-20-trace-chain-qa": [
    "biz",
    "epc",
    "fac",
    "parent",
    "times"
  ],
  "mfg-erg-isolation-distance-map": [
    "spill",
    "time",
    "un"
  ],
  "mfg-eu-cbam-embedded-carbon": [
    "imports",
    "imports_csv",
    "quarter"
  ],
  "mfg-eur1-hs-tariff-shift-check": [
    "components",
    "finished_hs",
    "max_non_orig_pct",
    "shift_digits"
  ],
  "mfg-ev-van-lastmile-range-plan": [
    "battery_wh",
    "cube_cap",
    "soc_start_pct",
    "stops",
    "temp_c",
    "wh_per_mi"
  ],
  "mfg-fefo-lot-pick-allocation": [
    "as_of",
    "lots",
    "lots_csv",
    "orders"
  ],
  "mfg-fillrate-type2-service-calc": [
    "mu",
    "qty",
    "safety_stock",
    "sigma",
    "sku"
  ],
  "mfg-fleet-deadhead-rpm-rollup": [
    "trips",
    "trips_csv"
  ]
}.items()}
CSV_MODES = {
  "mfg-dual-plant-tariff-scenario": [
    "quotes",
    "quotes_csv"
  ],
  "mfg-eu-cbam-embedded-carbon": [
    "imports",
    "imports_csv"
  ],
  "mfg-fefo-lot-pick-allocation": [
    "lots",
    "lots_csv"
  ],
  "mfg-fleet-deadhead-rpm-rollup": [
    "trips",
    "trips_csv"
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
    def render_putaway(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "rows" not in d or d.get("rows") is None:
            return u.need(tid, ["rows"])
        rows = d.get("rows")
        if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
            return u.inv(tid, "bad_assignments")
        seen = set(); tw = 0; hh = 0
        for r in rows:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_row")
            b = u.str_id(r.get("b"))
            if b is None:
                return u.inv(tid, "bad_row")
            if b in seen:
                return u.inv(tid, "dup_bin")
            seen.add(b)
            z = r.get("z"); kz = r.get("k")
            if z not in ("amb", "cold", "haz") or kz not in ("amb", "cold", "haz") or z != kz:
                return u.inv(tid, "zone_mismatch")
            q = r.get("q")
            if not isinstance(q, bool) or (q and z != "haz") or ((not q) and z == "haz"):
                return u.inv(tid, "hazmat_mismatch")
            h = u.int_in(r.get("h"), 1, 1000); x = u.int_in(r.get("x"), 1, 1000)
            g = u.int_in(r.get("g"), 1, 5000); y = u.int_in(r.get("y"), 1, 5000)
            if h is None or x is None or g is None or y is None:
                return u.inv(tid, "measure_bad")
            if h > x:
                return u.inv(tid, "height_exceeded")
            if g > y:
                return u.inv(tid, "weight_exceeded")
            v = r.get("v"); rv = r.get("r")
            if v not in ("A", "B", "C") or rv not in ("A", "B", "C") or v != rv:
                return u.inv(tid, "velocity_bad")
            tw += g
            if h > hh:
                hh = h
        return {"task_id": tid, "status": "valid", "bins": len(rows), "weight_kg": tw, "max_height_cm": hh}

    def render_drayage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("billed", "logged", "prepull", "lines", "total"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        bd = u.int_in(d.get("billed"), 0, 365); lg = u.int_in(d.get("logged"), 0, 365)
        if bd is None or lg is None:
            return u.inv(tid, "bad_days")
        if u.str_id(d.get("prepull")) is None:
            return u.inv(tid, "bad_prepull")
        ln = d.get("lines")
        if not isinstance(ln, list) or not (1 <= len(ln) <= 20):
            return u.inv(tid, "bad_lines")
        acc = 0
        for x in ln:
            c = u.int_in(x, 0, 1000000000)
            if c is None:
                return u.inv(tid, "bad_lines")
            acc += c
        tot = u.int_in(d.get("total"), 0, 10000000000)
        if tot is None:
            return u.inv(tid, "bad_total")
        if bd != lg:
            return u.inv(tid, "days_mismatch")
        if acc != tot:
            return u.inv(tid, "cents_mismatch")
        return {"task_id": tid, "status": "valid", "days": bd, "total_cents": acc, "lines": len(ln)}

    def render_un1845(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("awb", "packages", "pkg_max_kg", "belly_cap_kg"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("awb")) is None:
            return u.inv(tid, "bad_awb")
        pkgs = d.get("packages")
        if not isinstance(pkgs, list) or not (1 <= len(pkgs) <= 30):
            return u.inv(tid, "bad_packages")
        pmax = u.int_in(d.get("pkg_max_kg"), 1, 1000)
        bcap = u.int_in(d.get("belly_cap_kg"), 1, 20000)
        if pmax is None or bcap is None:
            return u.inv(tid, "bad_caps")
        total = 0
        for x in pkgs:
            kg = u.int_in(x, 0, 500)
            if kg is None:
                return u.inv(tid, "bad_packages")
            if kg > pmax:
                return u.inv(tid, "pkg_cap_exceeded")
            total += kg
        if total > bcap:
            return u.inv(tid, "belly_cap_exceeded")
        return {"task_id": tid, "status": "valid", "net_kg": total, "packages": len(pkgs)}

    def render_dscsa(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("ndc", "lot", "expiry", "ti", "th", "ts", "chain"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        pat = r"(?:[0-9]{5}-[0-9]{4}-[0-9]{2}|[0-9]{4}-[0-9]{4}-[0-9]{2}|[0-9]{5}-[0-9]{3}-[0-9]{2})"
        ndc = d.get("ndc")
        if not isinstance(ndc, str) or re.fullmatch(pat, ndc) is None:
            return u.inv(tid, "bad_ndc")
        if u.str_id(d.get("lot")) is None:
            return u.inv(tid, "bad_lot")
        exp = u.parse_date(d.get("expiry"))
        if exp is None or exp.isoformat() < "2026-01-01":
            return u.inv(tid, "bad_expiry")
        ti = u.int_in(d.get("ti"), 1, 1000000); th = u.int_in(d.get("th"), 1, 1000000)
        ts = u.int_in(d.get("ts"), 1, 1000000)
        if ti is None or th is None or ts is None:
            return u.inv(tid, "bad_quantity")
        evs = d.get("chain")
        if not isinstance(evs, list) or not (1 <= len(evs) <= 50):
            return u.inv(tid, "bad_chain")
        last = None; pos = 0
        for ev in evs:
            if not isinstance(ev, dict):
                return u.inv(tid, "bad_chain")
            s = u.int_in(ev.get("s"), 1, 1000000)
            o = u.str_id(ev.get("o"))
            if s is None or o is None:
                return u.inv(tid, "bad_chain")
            pos += 1
            if s != pos:
                return u.inv(tid, "chain_gap")
            if last is not None and o == last:
                return u.inv(tid, "chain_repeat")
            last = o
        return {"task_id": tid, "status": "valid", "ti": ti, "th": th, "ts": ts, "events": len(evs)}

    def render_sourcing(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if "wacc_bp" not in d or d.get("wacc_bp") is None:
            miss.append("wacc_bp")
        if d.get("quotes") is None and d.get("quotes_csv") is None:
            miss.append("quotes")
        if miss:
            return u.need(tid, miss)
        wacc = u.int_in(d.get("wacc_bp"), 0, 5000)
        if wacc is None:
            return u.inv(tid, "bad_wacc")
        items = []
        if d.get("quotes") is not None:
            raw = d.get("quotes")
            if not isinstance(raw, list) or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_quote")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_quote")
                o = u.str_id(r.get("o")); uc = u.int_in(r.get("u"), 0, 1000000000)
                dc = u.int_in(r.get("d"), 0, 10000); fc = u.int_in(r.get("f"), 0, 1000000000)
                td = u.int_in(r.get("t"), 0, 365); ft = r.get("fta")
                if o is None or uc is None or dc is None or fc is None or td is None or not isinstance(ft, bool):
                    return u.inv(tid, "bad_quote")
                items.append((o, uc, dc, fc, td, ft))
        else:
            cr = u.parse_csv(d.get("quotes_csv"), ("o", "u", "d", "f", "t", "fta"), max_rows=50)
            if not isinstance(cr, list) or not (1 <= len(cr) <= 50):
                return u.inv(tid, "bad_quote")
            for row in cr:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "bad_quote")
                o = u.str_id(row[0]); uc = u.csv_int(row[1], 0, 1000000000)
                dc = u.csv_int(row[2], 0, 10000); fc = u.csv_int(row[3], 0, 1000000000)
                td = u.csv_int(row[4], 0, 365); ft = u.csv_bool(row[5])
                if o is None or uc is None or dc is None or fc is None or td is None or ft is None:
                    return u.inv(tid, "bad_quote")
                items.append((o, uc, dc, fc, td, ft))
        bo = None; bc = None
        for (o, uc, dc, fc, td, ft) in items:
            duty = 0 if ft else u.div_he(uc * dc, 10000)
            cap = u.div_he(uc * td * wacc, 365 * 10000)
            landed = uc + duty + fc + cap
            if bc is None or landed < bc or (landed == bc and o < bo):
                bc = landed; bo = o
        return {"task_id": tid, "status": "valid", "origin": bo, "landed_cents": bc, "candidates": len(items)}

    RENDER_FNS = {
        "mfg-directed-putaway-rule-check": render_putaway,
        "mfg-drayage-chassis-accessorial": render_drayage,
        "mfg-dry-ice-un1845-air-cap": render_un1845,
        "mfg-dscsa-t3-pharma-audit": render_dscsa,
        "mfg-dual-plant-tariff-scenario": render_sourcing,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_940(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("ordered", "shipped", "bol", "auth_bols")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        ordered = d["ordered"]
        shipped = d["shipped"]
        if not isinstance(ordered, dict) or not isinstance(shipped, dict):
            return u.inv(tid, "bad_input")
        o = {}
        for k, v in ordered.items():
            if not isinstance(k, str):
                return u.inv(tid, "bad_input")
            n = u.int_in(v, 0, 1000000)
            if n is None:
                return u.inv(tid, "bad_input")
            o[k] = n
        s = {}
        for k, v in shipped.items():
            if not isinstance(k, str):
                return u.inv(tid, "bad_input")
            n = u.int_in(v, 0, 1000000)
            if n is None:
                return u.inv(tid, "bad_input")
            s[k] = n
        bol = u.str_id(d["bol"])
        if bol is None or not isinstance(d["auth_bols"], list):
            return u.inv(tid, "bad_input")
        auth = set()
        for x in d["auth_bols"]:
            sx = u.str_id(x)
            if sx is None:
                return u.inv(tid, "bad_input")
            auth.add(sx)
        short = sorted(k for k in o if o[k] > s.get(k, 0))
        unauth = bol not in auth
        ok = (len(short) == 0) and (not unauth)
        return {"task_id": tid, "status": "valid", "short_items": short,
                "unauthorized_bol": unauth, "ok": ok}

    def fn_render_943(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("shipped", "received", "damaged")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        maps = {}
        for f in req:
            m = d[f]
            if not isinstance(m, dict):
                return u.inv(tid, "bad_input")
            out = {}
            for k, v in m.items():
                if not isinstance(k, str):
                    return u.inv(tid, "bad_input")
                n = u.int_in(v, 0, 1000000)
                if n is None:
                    return u.inv(tid, "bad_input")
                out[k] = n
            maps[f] = out
        keys = sorted(set(maps["shipped"]) | set(maps["received"]) | set(maps["damaged"]))
        var = {}
        unresolved = []
        for k in keys:
            x = maps["shipped"].get(k, 0) - maps["received"].get(k, 0) - maps["damaged"].get(k, 0)
            var[k] = x
            if x != 0:
                unresolved.append(k)
        return {"task_id": tid, "status": "valid", "unresolved": unresolved, "variance": var}

    def fn_render_990(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("tendered", "responses", "sla_min")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        sla = u.int_in(d["sla_min"], 0, 1000000)
        if sla is None or not isinstance(d["tendered"], dict) or not isinstance(d["responses"], dict):
            return u.inv(tid, "bad_input")
        ten = {}
        for k, v in d["tendered"].items():
            if not isinstance(k, str):
                return u.inv(tid, "bad_input")
            n = u.int_in(v, 0, 1000000)
            if n is None:
                return u.inv(tid, "bad_input")
            ten[k] = n
        resp = {}
        for k, v in d["responses"].items():
            if not isinstance(k, str) or not isinstance(v, dict):
                return u.inv(tid, "bad_input")
            code = v.get("code")
            mn = u.int_in(v.get("min"), 0, 1000000)
            if not isinstance(code, str) or code not in ("A", "D") or mn is None:
                return u.inv(tid, "bad_input")
            resp[k] = (code, mn)
        matched = sorted(set(ten) & set(resp))
        accepted = sum(1 for k in matched if resp[k][0] == "A")
        late = sorted(k for k in matched if resp[k][1] - ten[k] > sla)
        return {"task_id": tid, "status": "valid", "accepted": accepted,
                "declined": len(matched) - accepted, "late_ids": late,
                "unmatched_responses": sorted(set(resp) - set(ten)),
                "no_response": sorted(set(ten) - set(resp))}

    def fn_render_997(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("outbound", "acks", "now_min")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        now = u.int_in(d["now_min"], 0, 10000000)
        if now is None or not isinstance(d["outbound"], dict) or not isinstance(d["acks"], dict):
            return u.inv(tid, "bad_input")
        outb = {}
        for k, v in d["outbound"].items():
            if not isinstance(k, str):
                return u.inv(tid, "bad_input")
            n = u.int_in(v, 0, 10000000)
            if n is None:
                return u.inv(tid, "bad_input")
            outb[k] = n
        acks = {}
        for k, v in d["acks"].items():
            if not isinstance(k, str) or not isinstance(v, dict):
                return u.inv(tid, "bad_input")
            st = v.get("status")
            sent = u.int_in(v.get("sent"), 0, 10000000)
            if not isinstance(st, str) or st not in ("A", "E", "R") or sent is None:
                return u.inv(tid, "bad_input")
            acks[k] = (st, sent)
        missing = sorted(k for k, t in outb.items() if k not in acks and now - t > 240)
        rej = sorted(k for k in acks if k in outb and acks[k][0] == "R")
        err = sorted(k for k in acks if k in outb and acks[k][0] == "E")
        acc = sum(1 for k in acks if k in outb and acks[k][0] == "A")
        return {"task_id": tid, "status": "valid", "missing_over_4h": missing,
                "rejected": rej, "errored": err, "accepted": acc,
                "unmatched_acks": sorted(set(acks) - set(outb))}

    def fn_render_codeco(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "events" not in d or d.get("events") is None:
            return u.need(tid, ["events"])
        evs = d["events"]
        if not isinstance(evs, list) or len(evs) == 0:
            return u.inv(tid, "bad_input")
        vm = {'A': 10, 'B': 12, 'C': 13, 'D': 14, 'E': 15, 'F': 16, 'G': 17, 'H': 18,
              'I': 19, 'J': 20, 'K': 21, 'L': 23, 'M': 24, 'N': 25, 'O': 26, 'P': 27,
              'Q': 28, 'R': 29, 'S': 30, 'T': 31, 'U': 32, 'V': 34, 'W': 35, 'X': 36,
              'Y': 37, 'Z': 38}

        def ok_cid(c):
            if not isinstance(c, str) or len(c) != 11:
                return False
            for ch in c[:4]:
                if ch not in vm:
                    return False
            for ch in c[4:]:
                if ch not in "0123456789":
                    return False
            tot = 0
            for i in range(10):
                ch = c[i]
                val = vm[ch] if ch in vm else (ord(ch) - 48)
                tot += val * (2 ** i)
            return (tot % 11) % 10 == (ord(c[10]) - 48)

        groups = {}
        for e in evs:
            if not isinstance(e, dict):
                return u.inv(tid, "bad_input")
            cid = e.get("cid")
            kind = e.get("kind")
            mn = u.int_in(e.get("min"), 0, 100000000)
            if not ok_cid(cid) or kind not in ("gate_in", "load", "discharge") or mn is None:
                return u.inv(tid, "bad_input")
            groups.setdefault(cid, []).append((kind, mn))
        dwell = {}
        for cid in sorted(groups):
            g = groups[cid]
            gates = [m for k, m in g if k == "gate_in"]
            ends = [m for k, m in g if k in ("load", "discharge")]
            if not gates:
                return u.inv(tid, "bad_input")
            start = min(gates)
            end = max(ends) if ends else max(m for _, m in g)
            if end < start:
                return u.inv(tid, "bad_input")
            dwell[cid] = u.div_he(end - start, 60)
        return {"task_id": tid, "status": "valid", "dwell_hours": dwell,
                "containers": len(dwell)}

    RENDER_FNS = {
        "mfg-edi-940-945-ship-reconcile": fn_render_940,
        "mfg-edi-943-944-transfer-audit": fn_render_943,
        "mfg-edi-990-tender-response": fn_render_990,
        "mfg-edi-997-func-ack-audit": fn_render_997,
        "mfg-edifact-codeco-gate-audit": fn_render_codeco,
    }
    return RENDER_FNS


def _init_b2():
    def fr_edifact(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("segments", "unit_price_cents")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        segs = d.get("segments")
        if not isinstance(segs, list) or not segs or any(not isinstance(s, str) or not s for s in segs):
            return u.inv(tid, "BAD_SEGMENTS")
        rel = d.get("release", "?")
        if not isinstance(rel, str) or len(rel) != 1 or rel in "+:":
            return u.inv(tid, "BAD_RELEASE")
        up = d.get("unit_price_cents")
        if isinstance(up, bool) or not isinstance(up, int) or up < 0 or up > 1000000000:
            return u.inv(tid, "BAD_PRICE")

        def split_seg(s):
            out, cur, esc = [], [], False
            for ch in s:
                if esc:
                    cur.append(ch)
                    esc = False
                elif ch == rel:
                    esc = True
                elif ch == "+":
                    out.append("".join(cur))
                    cur = []
                else:
                    cur.append(ch)
            if esc:
                return None
            out.append("".join(cur))
            return out

        open_msg, ref, cnt, msgs, lin, qty, moa = False, None, 0, 0, 0, 0, 0
        for s in segs:
            e = split_seg(s)
            if e is None or not e[0] or not e[0].isalpha():
                return u.inv(tid, "BAD_SEGMENT")
            tag = e[0]
            if tag == "UNH":
                if open_msg or len(e) < 2 or not e[1]:
                    return u.inv(tid, "BAD_UNH")
                open_msg, ref, cnt = True, e[1], 1
            elif tag == "UNT":
                if not open_msg or len(e) < 3:
                    return u.inv(tid, "BAD_UNT")
                if e[2] != ref or e[1] != str(cnt + 1):
                    return u.inv(tid, "UNT_COUNT")
                open_msg, msgs = False, msgs + 1
            else:
                if not open_msg:
                    return u.inv(tid, "ORPHAN_SEGMENT")
                cnt += 1
                if tag == "LIN":
                    lin += 1
                elif tag == "QTY":
                    if len(e) < 2 or ":" not in e[1]:
                        return u.inv(tid, "BAD_QTY")
                    v = e[1].split(":", 1)[1]
                    if not u.digits(v) or len(v) > 15:
                        return u.inv(tid, "BAD_QTY")
                    qty += int(v)
                elif tag == "MOA":
                    if len(e) < 2 or ":" not in e[1]:
                        return u.inv(tid, "BAD_MOA")
                    v = e[1].split(":", 1)[1]
                    if "." in v:
                        p = v.split(".")
                        if len(p) != 2 or not u.digits(p[0]) or not u.digits(p[1]) or len(p[0]) > 15 or len(p[1]) > 2:
                            return u.inv(tid, "BAD_MOA")
                        cents = int(p[0]) * 100 + int(p[1].ljust(2, "0"))
                    else:
                        if not u.digits(v) or len(v) > 15:
                            return u.inv(tid, "BAD_MOA")
                        cents = int(v) * 100
                    moa += cents
                else:
                    return u.inv(tid, "BAD_TAG")
        if open_msg or msgs == 0:
            return u.inv(tid, "BAD_MESSAGE")
        if qty * up != moa:
            return u.inv(tid, "MOA_TIE")
        return {"task_id": tid, "status": "valid", "message_count": msgs, "segment_total": len(segs),
                "lin_count": lin, "qty_total": qty, "moa_cents": moa}

    def fr_eol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("forecast", "redesign_year", "stock_qty", "open_po_qty", "scrap_pct")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        fc = d["forecast"]
        if not isinstance(fc, list) or not fc:
            return u.inv(tid, "BAD_FORECAST")

        def gi(v, lo, hi):
            if isinstance(v, bool) or not isinstance(v, int) or v < lo or v > hi:
                return None
            return v

        ry = gi(d["redesign_year"], 1900, 2200)
        st = gi(d["stock_qty"], 0, 1000000000000000)
        po = gi(d["open_po_qty"], 0, 1000000000000000)
        sp = gi(d["scrap_pct"], 0, 1000)
        if ry is None or st is None or po is None or sp is None:
            return u.inv(tid, "BAD_NUMBER")
        seen = set()
        demand = 0
        for it in fc:
            if not isinstance(it, dict):
                return u.inv(tid, "BAD_FORECAST")
            y = gi(it.get("year"), 1900, 2200)
            q = gi(it.get("qty"), 0, 1000000000000000)
            if y is None or q is None:
                return u.inv(tid, "BAD_FORECAST")
            if y in seen:
                return u.inv(tid, "DUP_YEAR")
            seen.add(y)
            if y <= ry:
                demand += int(q)
        net = demand - st - po
        if net < 0:
            net = 0
        ltb = u.div_he(net * (100 + sp), 100)
        return {"task_id": tid, "status": "valid", "horizon_demand": demand, "net_demand": net, "ltb_qty": ltb}

    def fr_epcis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("times", "biz", "fac", "epc", "parent")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        for k in req:
            if not isinstance(d[k], list) or not d[k]:
                return u.inv(tid, "BAD_LISTS")
        n = len(d["times"])
        if any(len(d[k]) != n for k in req):
            return u.inv(tid, "BAD_LISTS")
        if any(not isinstance(x, str) for k in req for x in d[k]):
            return u.inv(tid, "BAD_LISTS")
        times, biz, fac, epc, parent = d["times"], d["biz"], d["fac"], d["epc"], d["parent"]
        allowed = {"urn:cbv:shipping", "urn:cbv:receiving", "urn:cbv:commissioning"}
        prev = None
        for t in times:
            dt = u.parse_date(t)
            if dt is None:
                return u.inv(tid, "BAD_TIME")
            if prev is not None and dt < prev:
                return u.inv(tid, "NON_MONOTONIC")
            prev = dt
        for b in biz:
            if b not in allowed:
                return u.inv(tid, "BAD_BIZSTEP")
        for e in epc:
            if not e:
                return u.inv(tid, "BAD_EPC")
        if len(set(epc)) != n:
            return u.inv(tid, "DUP_EPC")
        pos = {e: i for i, e in enumerate(epc)}
        for i in range(n):
            if not fac[i]:
                return u.inv(tid, "BAD_FACILITY")
            p = parent[i]
            if p:
                if p == epc[i] or p not in pos or pos[p] >= i:
                    return u.inv(tid, "BAD_PARENT")
        handoffs = 0
        for i in range(1, n):
            if fac[i] != fac[i - 1]:
                if parent[i] != epc[i - 1]:
                    return u.inv(tid, "HANDOFF_GAP")
                handoffs += 1
        return {"task_id": tid, "status": "valid", "event_count": n, "epc_count": n, "handoffs": handoffs}

    def fr_erg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("un", "spill", "time")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        table = {
            "UN1090": ("127", 50, 100, 50, 100, 300, 800, 500, 1000),
            "UN1203": ("128", 50, 100, 50, 100, 300, 800, 500, 1000),
            "UN1017": ("124", 60, 200, 100, 300, 500, 1500, 1000, 3000),
        }
        raw_un, spill, tm = d["un"], d["spill"], d["time"]
        if not isinstance(raw_un, str) or not raw_un or len(raw_un) > 16:
            return u.inv(tid, "BAD_UN")
        key = raw_un.strip().upper()
        if key not in table:
            return u.inv(tid, "UNKNOWN_UN")
        if not isinstance(spill, str) or spill not in ("small", "large"):
            return u.inv(tid, "BAD_SPILL")
        if not isinstance(tm, str) or tm not in ("day", "night"):
            return u.inv(tid, "BAD_TIME")
        guide, sd, sn, sed, sen, ld, ln, led, len_ = table[key]
        if spill == "small":
            iso = sd if tm == "day" else sn
            evac = sed if tm == "day" else sen
        else:
            iso = ld if tm == "day" else ln
            evac = led if tm == "day" else len_
        if iso < 0 or evac < 0 or iso > 100000 or evac > 100000:
            return u.inv(tid, "DIST_BOUND")
        return {"task_id": tid, "status": "valid", "guide": guide, "isolation_m": iso, "evacuation_m": evac}

    def fr_cbam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "quarter" not in d or d["quarter"] is None or d["quarter"] == "":
            return u.need(tid, ["quarter"])
        q = d["quarter"]
        if not isinstance(q, str) or len(q) > 16:
            return u.inv(tid, "BAD_QUARTER")
        has_j = "imports" in d and d["imports"] is not None
        has_c = "imports_csv" in d and d["imports_csv"] not in (None, "")
        if not has_j and not has_c:
            return u.need(tid, ["imports", "imports_csv"])
        if has_j and has_c:
            return u.inv(tid, "AMBIGUOUS_IMPORTS")
        table = {"720851": (1800, 300), "760110": (1600, 400), "720712": (1700, 350)}
        rows = []
        if has_c:
            raw = d["imports_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            rr = u.parse_csv(raw, ("cn_code", "mass_kg", "precursor_kg"))
            if rr is None or not rr:
                return u.inv(tid, "BAD_CSV")
            for r in rr:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "BAD_CSV")
                cn = r[0]
                if not isinstance(cn, str) or len(cn) != 6 or any(c < "0" or c > "9" for c in cn):
                    return u.inv(tid, "BAD_CN")
                m = u.csv_int(r[1], 0, 1000000000)
                p = u.csv_int(r[2], 0, 1000000000)
                if m is None or p is None:
                    return u.inv(tid, "BAD_NUM")
                rows.append((cn, m, p))
        else:
            imp = d["imports"]
            if not isinstance(imp, list) or not imp:
                return u.inv(tid, "BAD_IMPORTS")
            for it in imp:
                if not isinstance(it, dict):
                    return u.inv(tid, "BAD_IMPORTS")
                cn = it.get("cn_code")
                if not isinstance(cn, str) or len(cn) != 6 or any(c < "0" or c > "9" for c in cn):
                    return u.inv(tid, "BAD_CN")
                m, p = it.get("mass_kg"), it.get("precursor_kg")
                if isinstance(m, bool) or not isinstance(m, int) or m < 0 or m > 1000000000:
                    return u.inv(tid, "BAD_NUM")
                if isinstance(p, bool) or not isinstance(p, int) or p < 0 or p > 1000000000:
                    return u.inv(tid, "BAD_NUM")
                rows.append((cn, m, p))
        tm = tp = nd = ni = 0
        for cn, m, p in rows:
            if cn not in table:
                return u.inv(tid, "UNKNOWN_CN")
            if p > m:
                return u.inv(tid, "PRECURSOR_BALANCE")
            a, b = table[cn]
            tm += m
            tp += p
            nd += m * a
            ni += m * b
        return {"task_id": tid, "status": "valid", "quarter": q, "row_count": len(rows),
                "total_mass_kg": tm, "precursor_kg": tp, "direct_tco2e": u.div_he(nd, 1000000),
                "indirect_tco2e": u.div_he(ni, 1000000), "total_tco2e": u.div_he(nd + ni, 1000000)}

    RENDER_FNS = {
        "mfg-edifact-desadv-invoic-tie": fr_edifact,
        "mfg-eol-ltb-bridge-buy-calc": fr_eol,
        "mfg-epcis-20-trace-chain-qa": fr_epcis,
        "mfg-erg-isolation-distance-map": fr_erg,
        "mfg-eu-cbam-embedded-carbon": fr_cbam,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_hs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("finished_hs", "shift_digits", "max_non_orig_pct", "components")
        miss = [k for k in keys if d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        fh = u.str_id(d.get("finished_hs"))
        sd = u.int_in(d.get("shift_digits"), 4, 6)
        mp = u.int_in(d.get("max_non_orig_pct"), 0, 100)
        comps = d.get("components")
        if fh is None or len(fh) != 6 or not u.digits(fh):
            return u.inv(tid, "bad_input")
        if sd is None or sd not in (4, 6) or mp is None:
            return u.inv(tid, "bad_input")
        if not isinstance(comps, list) or len(comps) < 1 or len(comps) > 50:
            return u.inv(tid, "bad_input")
        total = 0
        nonval = 0
        shift_ok = True
        for c in comps:
            if not isinstance(c, dict):
                return u.inv(tid, "bad_input")
            hs = u.str_id(c.get("hs"))
            orig = c.get("orig")
            val = u.int_in(c.get("val"), 0, 10 ** 12)
            if hs is None or len(hs) != 6 or not u.digits(hs):
                return u.inv(tid, "bad_input")
            if type(orig) is not bool or val is None:
                return u.inv(tid, "bad_input")
            total += val
            if not orig:
                nonval += val
                if sd == 4:
                    if hs[:4] == fh[:4]:
                        shift_ok = False
                else:
                    if hs == fh:
                        shift_ok = False
        if total <= 0:
            return u.inv(tid, "bad_input")
        pct_bp = u.div_he(nonval * 10000, total)
        cap_ok = pct_bp <= mp * 100
        return {
            "task_id": tid, "status": "valid",
            "shift_ok": shift_ok, "value_cap_ok": cap_ok,
            "non_orig_pct_bp": pct_bp, "non_orig_value": nonval,
            "total_value": total, "all_ok": shift_ok and cap_ok,
        }

    def fn_render_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("stops", "cube_cap", "battery_wh", "wh_per_mi", "soc_start_pct", "temp_c")
        miss = [k for k in keys if d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        stops = d.get("stops")
        cap = u.int_in(d.get("cube_cap"), 1, 10 ** 9)
        bat = u.int_in(d.get("battery_wh"), 1, 10 ** 9)
        wpm = u.int_in(d.get("wh_per_mi"), 1, 10 ** 6)
        soc = u.int_in(d.get("soc_start_pct"), 0, 100)
        temp = u.int_in(d.get("temp_c"), -40, 60)
        if cap is None or bat is None or wpm is None or soc is None or temp is None:
            return u.inv(tid, "bad_input")
        if not isinstance(stops, list) or len(stops) < 1 or len(stops) > 50:
            return u.inv(tid, "bad_input")
        time_ok = True
        t = 480
        total_mi = 0
        total_cube = 0
        for it in stops:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            dist = u.int_in(it.get("d"), 1, 10 ** 6)
            ws = u.int_in(it.get("ws"), 0, 100000)
            we = u.int_in(it.get("we"), 0, 100000)
            cub = u.int_in(it.get("c"), 0, 10 ** 6)
            if dist is None or ws is None or we is None or cub is None or ws > we:
                return u.inv(tid, "bad_input")
            total_mi += dist
            total_cube += cub
            arrival = t + dist * 2
            start = arrival if arrival > ws else ws
            if start > we:
                time_ok = False
            t = start + 5
        derate = 0 if temp >= 20 else min(40, (20 - temp) * 2)
        eff = u.div_he(wpm * (100 + derate), 100)
        cube_ok = total_cube <= cap
        start_wh = u.div_he(bat * soc, 100)
        rem = start_wh - eff * total_mi
        soc_ok = rem * 100 >= 15 * bat
        arrival_pct = u.div_he(rem * 100, bat)
        return {
            "task_id": tid, "status": "valid",
            "derate_pct": derate, "eff_wh_per_mi": eff,
            "total_mi": total_mi, "total_cube": total_cube,
            "time_ok": time_ok, "cube_ok": cube_ok, "soc_ok": soc_ok,
            "feasible": time_ok and cube_ok and soc_ok,
            "arrival_soc_pct": arrival_pct,
        }

    def fn_render_fefo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("as_of") is None:
            miss.append("as_of")
        if d.get("orders") is None:
            miss.append("orders")
        has_csv = d.get("lots_csv") is not None
        has_lots = d.get("lots") is not None
        if not has_csv and not has_lots:
            miss.append("lots")
        if miss:
            return u.need(tid, sorted(miss))
        as_of = u.parse_date(d.get("as_of"))
        orders = d.get("orders")
        if as_of is None or not isinstance(orders, list) or not (1 <= len(orders) <= 50):
            return u.inv(tid, "bad_input")
        parsed_orders = []
        for o in orders:
            if not isinstance(o, dict):
                return u.inv(tid, "bad_input")
            sku = u.str_id(o.get("sku"))
            qty = u.int_in(o.get("qty"), 1, 10 ** 9)
            md = u.int_in(o.get("min_days"), 0, 3650)
            if sku is None or qty is None or md is None:
                return u.inv(tid, "bad_input")
            parsed_orders.append((sku, qty, md))
        lots = []
        if has_csv:
            raw = d.get("lots_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("lot", "sku", "exp", "qty"), max_rows=50)
            if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_input")
                lot = u.str_id(r[0])
                sku = u.str_id(r[1])
                exp = u.parse_date(r[2])
                qty = u.csv_int(r[3], 1, 10 ** 9)
                if lot is None or sku is None or exp is None or qty is None:
                    return u.inv(tid, "bad_input")
                lots.append([lot, sku, exp, qty])
        else:
            src = d.get("lots")
            if not isinstance(src, list) or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_input")
            for it in src:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                lot = u.str_id(it.get("lot"))
                sku = u.str_id(it.get("sku"))
                exp = u.parse_date(it.get("exp"))
                qty = u.int_in(it.get("qty"), 1, 10 ** 9)
                if lot is None or sku is None or exp is None or qty is None:
                    return u.inv(tid, "bad_input")
                lots.append([lot, sku, exp, qty])
        left = [x[3] for x in lots]
        seq = sorted(range(len(lots)), key=lambda i: (lots[i][2], lots[i][0]))
        picks = []
        allocated = 0
        unfilled = 0
        ordered_qty = 0
        for sku, qty, md in parsed_orders:
            ordered_qty += qty
            need = qty
            for i in seq:
                if need <= 0:
                    break
                if lots[i][1] != sku or left[i] <= 0:
                    continue
                if (lots[i][2] - as_of).days < md:
                    continue
                take = need if need < left[i] else left[i]
                if take > 0:
                    picks.append({"lot": lots[i][0], "qty": take})
                    left[i] -= take
                    need -= take
                    allocated += take
            unfilled += need
        total_lot = sum(x[3] for x in lots)
        remaining = total_lot - allocated
        cons = allocated + remaining == total_lot and sum(p["qty"] for p in picks) == allocated
        return {
            "task_id": tid, "status": "valid",
            "fully_allocated": unfilled == 0, "allocated_qty": allocated,
            "ordered_qty": ordered_qty, "unfilled_qty": unfilled,
            "total_lot_qty": total_lot, "remaining_qty": remaining,
            "conservation_ok": cons, "picks": picks,
        }

    def fn_render_fill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("sku", "mu", "sigma", "qty", "safety_stock")
        miss = [k for k in keys if d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        sku = u.str_id(d.get("sku"))
        mu = u.int_in(d.get("mu"), 0, 10 ** 9)
        sigma = u.int_in(d.get("sigma"), 1, 10 ** 9)
        qty = u.int_in(d.get("qty"), 1, 10 ** 9)
        safety = u.int_in(d.get("safety_stock"), 0, 10 ** 9)
        if sku is None or mu is None or sigma is None or qty is None or safety is None:
            return u.inv(tid, "bad_input")
        tbl = (398942, 350935, 306895, 266761, 230439, 197797, 168673, 142879,
               120207, 100431, 83315, 68620, 56102, 45528, 36668, 29307, 23242,
               18288, 14276, 11054, 8491, 6468, 4887, 3662, 2720, 2004, 1464,
               1060, 761, 542, 382, 267, 185, 127, 87, 58, 39, 26, 17, 11, 7)

        def lmicro(z):
            if z <= 0:
                return tbl[0]
            if z >= 4000:
                return tbl[40]
            i = z // 100
            f = z % 100
            a = tbl[i]
            if f == 0:
                return a
            b = tbl[i + 1]
            return a - u.div_he((a - b) * f, 100)

        z_milli = u.div_he(safety * 1000, sigma)
        lm = lmicro(z_milli)
        ebo = u.div_he(sigma * lm, 1000000)
        fill_bp = 10000 - u.div_he(ebo * 10000, qty)
        if fill_bp < 0:
            fill_bp = 0
        if fill_bp > 10000:
            fill_bp = 10000

        def solve(target):
            rhs = qty * (10000 - target) * 1000000
            z = 0
            while z <= 6000:
                val = lmicro(z)
                if sigma * val * 10000 <= rhs:
                    break
                z += 10
            if z > 6000:
                z = 6000
            s = (z * sigma + 999) // 1000
            return s

        s98 = solve(9800)
        s99 = solve(9900)
        return {
            "task_id": tid, "status": "valid",
            "z_milli": z_milli, "l_micro": lm, "ebo_units": ebo,
            "fill_rate_bp": fill_bp,
            "safety_98": s98, "safety_99": s99,
            "reorder_98": mu + s98, "reorder_99": mu + s99,
        }

    def fn_render_fleet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("trips") is None and d.get("trips_csv") is None:
            return u.need(tid, ["trips"])
        trips = []
        if d.get("trips_csv") is not None:
            raw = d.get("trips_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("truck", "status", "start_odo", "end_odo", "revenue_cents"), max_rows=50)
            if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_input")
                truck = u.str_id(r[0])
                status = r[1]
                so = u.csv_int(r[2], 0, 10 ** 9)
                eo = u.csv_int(r[3], 0, 10 ** 9)
                rev = u.csv_int(r[4], 0, 10 ** 12)
                if truck is None or status not in ("empty", "loaded") or so is None or eo is None or rev is None or eo <= so:
                    return u.inv(tid, "bad_input")
                trips.append((truck, status, so, eo, rev))
        else:
            src = d.get("trips")
            if not isinstance(src, list) or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_input")
            for it in src:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                truck = u.str_id(it.get("truck"))
                status = it.get("status")
                so = u.int_in(it.get("start_odo"), 0, 10 ** 9)
                eo = u.int_in(it.get("end_odo"), 0, 10 ** 9)
                rev = u.int_in(it.get("revenue_cents"), 0, 10 ** 12)
                if truck is None or not isinstance(status, str) or status not in ("empty", "loaded"):
                    return u.inv(tid, "bad_input")
                if so is None or eo is None or rev is None or eo <= so:
                    return u.inv(tid, "bad_input")
                trips.append((truck, status, so, eo, rev))
        ordered = sorted(trips, key=lambda x: (x[0], x[2], x[3]))
        continuity = True
        prev_truck = None
        prev_end = None
        for tr in ordered:
            if tr[0] == prev_truck and tr[2] != prev_end:
                continuity = False
            prev_truck = tr[0]
            prev_end = tr[3]
        empty = 0
        loaded = 0
        revenue = 0
        for tr in trips:
            m = tr[3] - tr[2]
            if tr[1] == "empty":
                empty += m
            else:
                loaded += m
                revenue += tr[4]
        total = empty + loaded
        deadhead_bp = u.div_he(empty * 10000, total)
        rpm = u.div_he(revenue * 10, loaded) if loaded > 0 else 0
        return {
            "task_id": tid, "status": "valid",
            "continuity_ok": continuity, "total_miles": total,
            "empty_miles": empty, "loaded_miles": loaded,
            "deadhead_pct_bp": deadhead_bp, "loaded_rpm_milli_usd": rpm,
        }

    RENDER_FNS = {
        "mfg-eur1-hs-tariff-shift-check": fn_render_hs,
        "mfg-ev-van-lastmile-range-plan": fn_render_ev,
        "mfg-fefo-lot-pick-allocation": fn_render_fefo,
        "mfg-fillrate-type2-service-calc": fn_render_fill,
        "mfg-fleet-deadhead-rpm-rollup": fn_render_fleet,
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
