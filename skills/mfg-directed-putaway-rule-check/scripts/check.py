#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-directed-putaway-rule-check."""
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
    def check_putaway(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "rows" not in d or d.get("rows") is None:
            return u.need(tid, ["rows"])
        arr = d.get("rows")
        if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
            return u.inv(tid, "bad_assignments")
        bins = set(); sw = 0; th = 0
        for it in arr:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_row")
            bid = u.str_id(it.get("b"))
            if bid is None:
                return u.inv(tid, "bad_row")
            if bid in bins:
                return u.inv(tid, "dup_bin")
            bins.add(bid)
            z1 = it.get("z"); z2 = it.get("k")
            if z1 not in ("amb", "cold", "haz") or z2 not in ("amb", "cold", "haz") or z1 != z2:
                return u.inv(tid, "zone_mismatch")
            hz = it.get("q")
            if not isinstance(hz, bool):
                return u.inv(tid, "hazmat_mismatch")
            if hz and z1 != "haz":
                return u.inv(tid, "hazmat_mismatch")
            if (not hz) and z1 == "haz":
                return u.inv(tid, "hazmat_mismatch")
            ph = u.int_in(it.get("h"), 1, 1000); mx = u.int_in(it.get("x"), 1, 1000)
            pw = u.int_in(it.get("g"), 1, 5000); my = u.int_in(it.get("y"), 1, 5000)
            if ph is None or mx is None or pw is None or my is None:
                return u.inv(tid, "measure_bad")
            if ph > mx:
                return u.inv(tid, "height_exceeded")
            if pw > my:
                return u.inv(tid, "weight_exceeded")
            pv = it.get("v"); bv = it.get("r")
            if pv not in ("A", "B", "C") or bv not in ("A", "B", "C") or pv != bv:
                return u.inv(tid, "velocity_bad")
            sw += pw
            if ph > th:
                th = ph
        return {"task_id": tid, "status": "valid", "bins": len(arr), "weight_kg": sw, "max_height_cm": th}

    def check_drayage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("billed", "logged", "prepull", "lines", "total") if (k not in d or d.get(k) is None)]
        if miss:
            return u.need(tid, miss)
        billed = u.int_in(d.get("billed"), 0, 365); logged = u.int_in(d.get("logged"), 0, 365)
        if billed is None or logged is None:
            return u.inv(tid, "bad_days")
        if u.str_id(d.get("prepull")) is None:
            return u.inv(tid, "bad_prepull")
        lines = d.get("lines")
        if not isinstance(lines, list) or len(lines) < 1 or len(lines) > 20:
            return u.inv(tid, "bad_lines")
        s = 0
        for v in lines:
            c = u.int_in(v, 0, 1000000000)
            if c is None:
                return u.inv(tid, "bad_lines")
            s += c
        total = u.int_in(d.get("total"), 0, 10000000000)
        if total is None:
            return u.inv(tid, "bad_total")
        if billed != logged:
            return u.inv(tid, "days_mismatch")
        if s != total:
            return u.inv(tid, "cents_mismatch")
        return {"task_id": tid, "status": "valid", "days": billed, "total_cents": s, "lines": len(lines)}

    def check_un1845(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("awb", "packages", "pkg_max_kg", "belly_cap_kg") if (k not in d or d.get(k) is None)]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("awb")) is None:
            return u.inv(tid, "bad_awb")
        pl = d.get("packages")
        if not isinstance(pl, list) or len(pl) < 1 or len(pl) > 30:
            return u.inv(tid, "bad_packages")
        pmax = u.int_in(d.get("pkg_max_kg"), 1, 1000)
        bcap = u.int_in(d.get("belly_cap_kg"), 1, 20000)
        if pmax is None or bcap is None:
            return u.inv(tid, "bad_caps")
        total = 0
        for it in pl:
            kg = u.int_in(it, 0, 500)
            if kg is None:
                return u.inv(tid, "bad_packages")
            if kg > pmax:
                return u.inv(tid, "pkg_cap_exceeded")
            total += kg
        if total > bcap:
            return u.inv(tid, "belly_cap_exceeded")
        return {"task_id": tid, "status": "valid", "net_kg": total, "packages": len(pl)}

    def check_dscsa(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("ndc", "lot", "expiry", "ti", "th", "ts", "chain") if (k not in d or d.get(k) is None)]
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
        ch = d.get("chain")
        if not isinstance(ch, list) or len(ch) < 1 or len(ch) > 50:
            return u.inv(tid, "bad_chain")
        prev = None; idx = 0
        for it in ch:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_chain")
            sq = u.int_in(it.get("s"), 1, 1000000)
            own = u.str_id(it.get("o"))
            if sq is None or own is None:
                return u.inv(tid, "bad_chain")
            idx += 1
            if sq != idx:
                return u.inv(tid, "chain_gap")
            if prev is not None and own == prev:
                return u.inv(tid, "chain_repeat")
            prev = own
        return {"task_id": tid, "status": "valid", "ti": ti, "th": th, "ts": ts, "events": len(ch)}

    def check_sourcing(tid, d, u):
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
        qv = d.get("quotes")
        if qv is not None:
            if not isinstance(qv, list) or len(qv) < 1 or len(qv) > 50:
                return u.inv(tid, "bad_quote")
            for it in qv:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_quote")
                org = u.str_id(it.get("o")); unit = u.int_in(it.get("u"), 0, 1000000000)
                dbp = u.int_in(it.get("d"), 0, 10000); fr = u.int_in(it.get("f"), 0, 1000000000)
                days = u.int_in(it.get("t"), 0, 365); fta = it.get("fta")
                if org is None or unit is None or dbp is None or fr is None or days is None or not isinstance(fta, bool):
                    return u.inv(tid, "bad_quote")
                items.append((org, unit, dbp, fr, days, fta))
        else:
            rows = u.parse_csv(d.get("quotes_csv"), ("o", "u", "d", "f", "t", "fta"), max_rows=50)
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_quote")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "bad_quote")
                org = u.str_id(row[0]); unit = u.csv_int(row[1], 0, 1000000000)
                dbp = u.csv_int(row[2], 0, 10000); fr = u.csv_int(row[3], 0, 1000000000)
                days = u.csv_int(row[4], 0, 365); fta = u.csv_bool(row[5])
                if org is None or unit is None or dbp is None or fr is None or days is None or fta is None:
                    return u.inv(tid, "bad_quote")
                items.append((org, unit, dbp, fr, days, fta))
        wo = None; wc = None
        for (org, unit, dbp, fr, days, fta) in items:
            duty = 0 if fta else u.div_he(unit * dbp, 10000)
            carry = u.div_he(unit * days * wacc, 365 * 10000)
            cost = unit + duty + fr + carry
            if wc is None or cost < wc or (cost == wc and org < wo):
                wc = cost; wo = org
        return {"task_id": tid, "status": "valid", "origin": wo, "landed_cents": wc, "candidates": len(items)}

    CHECK_FNS = {
        "mfg-directed-putaway-rule-check": check_putaway,
        "mfg-drayage-chassis-accessorial": check_drayage,
        "mfg-dry-ice-un1845-air-cap": check_un1845,
        "mfg-dscsa-t3-pharma-audit": check_dscsa,
        "mfg-dual-plant-tariff-scenario": check_sourcing,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_940(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("ordered", "shipped", "bol", "auth_bols")
        absent = []
        for f in fields:
            if f not in d or d[f] is None:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        od, sh = d["ordered"], d["shipped"]
        if not isinstance(od, dict) or not isinstance(sh, dict):
            return u.inv(tid, "bad_input")
        on, sn = {}, {}
        for src, dst in ((od, on), (sh, sn)):
            for k, v in src.items():
                if not isinstance(k, str):
                    return u.inv(tid, "bad_input")
                x = u.int_in(v, 0, 1000000)
                if x is None:
                    return u.inv(tid, "bad_input")
                dst[k] = x
        bol = u.str_id(d["bol"])
        al = d["auth_bols"]
        if bol is None or not isinstance(al, list):
            return u.inv(tid, "bad_input")
        aset = set()
        for a in al:
            x = u.str_id(a)
            if x is None:
                return u.inv(tid, "bad_input")
            aset.add(x)
        shorts = []
        for k in sorted(on):
            if on[k] > sn.get(k, 0):
                shorts.append(k)
        bad = bol not in aset
        return {"task_id": tid, "status": "valid", "short_items": shorts,
                "unauthorized_bol": bad, "ok": (not shorts) and (not bad)}

    def fn_check_943(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("shipped", "received", "damaged")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        parsed = {}
        for f in fields:
            src = d[f]
            if not isinstance(src, dict):
                return u.inv(tid, "bad_input")
            dst = {}
            for k, v in src.items():
                if not isinstance(k, str):
                    return u.inv(tid, "bad_input")
                x = u.int_in(v, 0, 1000000)
                if x is None:
                    return u.inv(tid, "bad_input")
                dst[k] = x
            parsed[f] = dst
        allk = set(parsed["shipped"]) | set(parsed["received"]) | set(parsed["damaged"])
        variance = {}
        unresolved = []
        for k in sorted(allk):
            v = parsed["shipped"].get(k, 0) - parsed["received"].get(k, 0) - parsed["damaged"].get(k, 0)
            variance[k] = v
            if v != 0:
                unresolved.append(k)
        return {"task_id": tid, "status": "valid", "unresolved": unresolved, "variance": variance}

    def fn_check_990(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("tendered", "responses", "sla_min")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        sla = u.int_in(d["sla_min"], 0, 1000000)
        if sla is None:
            return u.inv(tid, "bad_input")
        if not isinstance(d["tendered"], dict) or not isinstance(d["responses"], dict):
            return u.inv(tid, "bad_input")
        ten = {}
        for k, v in d["tendered"].items():
            if not isinstance(k, str):
                return u.inv(tid, "bad_input")
            x = u.int_in(v, 0, 1000000)
            if x is None:
                return u.inv(tid, "bad_input")
            ten[k] = x
        resp = {}
        for k, v in d["responses"].items():
            if not isinstance(k, str) or not isinstance(v, dict):
                return u.inv(tid, "bad_input")
            code = v.get("code")
            mn = u.int_in(v.get("min"), 0, 1000000)
            if not isinstance(code, str) or code != "A" and code != "D" or mn is None:
                return u.inv(tid, "bad_input")
            resp[k] = (code, mn)
        matched = sorted(set(ten).intersection(resp))
        acc = 0
        late = []
        for k in matched:
            if resp[k][0] == "A":
                acc += 1
            if resp[k][1] - ten[k] > sla:
                late.append(k)
        return {"task_id": tid, "status": "valid", "accepted": acc,
                "declined": len(matched) - acc, "late_ids": late,
                "unmatched_responses": sorted(set(resp) - set(ten)),
                "no_response": sorted(set(ten) - set(resp))}

    def fn_check_997(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("outbound", "acks", "now_min")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        now = u.int_in(d["now_min"], 0, 10000000)
        if now is None or not isinstance(d["outbound"], dict) or not isinstance(d["acks"], dict):
            return u.inv(tid, "bad_input")
        outb = {}
        for k, v in d["outbound"].items():
            if not isinstance(k, str):
                return u.inv(tid, "bad_input")
            x = u.int_in(v, 0, 10000000)
            if x is None:
                return u.inv(tid, "bad_input")
            outb[k] = x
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
        rejected = sorted(k for k in acks if k in outb and acks[k][0] == "R")
        errored = sorted(k for k in acks if k in outb and acks[k][0] == "E")
        accepted = 0
        for k in acks:
            if k in outb and acks[k][0] == "A":
                accepted += 1
        return {"task_id": tid, "status": "valid", "missing_over_4h": missing,
                "rejected": rejected, "errored": errored, "accepted": accepted,
                "unmatched_acks": sorted(set(acks) - set(outb))}

    def fn_check_codeco(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "events" not in d or d["events"] is None:
            return u.need(tid, ["events"])
        evs = d["events"]
        if not isinstance(evs, list) or not evs:
            return u.inv(tid, "bad_input")
        vm = {'A': 10, 'B': 12, 'C': 13, 'D': 14, 'E': 15, 'F': 16, 'G': 17, 'H': 18,
              'I': 19, 'J': 20, 'K': 21, 'L': 23, 'M': 24, 'N': 25, 'O': 26, 'P': 27,
              'Q': 28, 'R': 29, 'S': 30, 'T': 31, 'U': 32, 'V': 34, 'W': 35, 'X': 36,
              'Y': 37, 'Z': 38}
        digs = "0123456789"
        groups = {}
        for e in evs:
            if not isinstance(e, dict):
                return u.inv(tid, "bad_input")
            c = e.get("cid")
            kind = e.get("kind")
            mn = u.int_in(e.get("min"), 0, 100000000)
            if not isinstance(c, str) or len(c) != 11 or kind not in ("gate_in", "load", "discharge") or mn is None:
                return u.inv(tid, "bad_input")
            if any(ch not in vm for ch in c[:4]) or any(ch not in digs for ch in c[4:]):
                return u.inv(tid, "bad_input")
            tot = 0
            for i, ch in enumerate(c[:10]):
                tot += (vm[ch] if ch in vm else (ord(ch) - 48)) * (2 ** i)
            if (tot % 11) % 10 != ord(c[10]) - 48:
                return u.inv(tid, "bad_input")
            groups.setdefault(c, []).append((kind, mn))
        out = {}
        for c in sorted(groups):
            rows = groups[c]
            gs = [m for k, m in rows if k == "gate_in"]
            ex = [m for k, m in rows if k == "load" or k == "discharge"]
            if not gs:
                return u.inv(tid, "bad_input")
            st = min(gs)
            en = max(ex) if ex else max(m for _, m in rows)
            if en < st:
                return u.inv(tid, "bad_input")
            out[c] = u.div_he(en - st, 60)
        return {"task_id": tid, "status": "valid", "dwell_hours": out, "containers": len(out)}

    CHECK_FNS = {
        "mfg-edi-940-945-ship-reconcile": fn_check_940,
        "mfg-edi-943-944-transfer-audit": fn_check_943,
        "mfg-edi-990-tender-response": fn_check_990,
        "mfg-edi-997-func-ack-audit": fn_check_997,
        "mfg-edifact-codeco-gate-audit": fn_check_codeco,
    }
    return CHECK_FNS


def _init_b2():
    def ck_edifact(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        for k in ("segments", "unit_price_cents"):
            if k not in d or d[k] is None or d[k] == "":
                return u.need(tid, [k for k in ("segments", "unit_price_cents") if k not in d or d[k] is None or d[k] == ""])
        segs = d["segments"]
        if type(segs) is not list or len(segs) == 0:
            return u.inv(tid, "BAD_SEGMENTS")
        for s in segs:
            if type(s) is not str or len(s) == 0:
                return u.inv(tid, "BAD_SEGMENTS")
        rel = d.get("release", "?")
        if type(rel) is not str or len(rel) != 1 or rel == "+" or rel == ":":
            return u.inv(tid, "BAD_RELEASE")
        up = d["unit_price_cents"]
        if type(up) is bool or type(up) is not int or up < 0 or up > 1000000000:
            return u.inv(tid, "BAD_PRICE")
        open_msg, ref, cnt, msgs, lin, qty, moa = False, "", 0, 0, 0, 0, 0
        for s in segs:
            parts, buf, esc = [], "", False
            for ch in s:
                if esc:
                    buf += ch
                    esc = False
                elif ch == rel:
                    esc = True
                elif ch == "+":
                    parts.append(buf)
                    buf = ""
                else:
                    buf += ch
            if esc:
                return u.inv(tid, "BAD_SEGMENT")
            parts.append(buf)
            tag = parts[0]
            if len(tag) == 0 or not tag.isalpha():
                return u.inv(tid, "BAD_SEGMENT")
            if tag == "UNH":
                if open_msg or len(parts) < 2 or not parts[1]:
                    return u.inv(tid, "BAD_UNH")
                open_msg, ref, cnt = True, parts[1], 1
            elif tag == "UNT":
                if not open_msg or len(parts) < 3:
                    return u.inv(tid, "BAD_UNT")
                if parts[2] != ref or parts[1] != str(cnt + 1):
                    return u.inv(tid, "UNT_COUNT")
                open_msg, msgs = False, msgs + 1
            else:
                if not open_msg:
                    return u.inv(tid, "ORPHAN_SEGMENT")
                cnt += 1
                if tag == "LIN":
                    lin += 1
                elif tag == "QTY":
                    if len(parts) < 2 or ":" not in parts[1]:
                        return u.inv(tid, "BAD_QTY")
                    val = parts[1].split(":", 1)[1]
                    if not u.digits(val) or len(val) > 15:
                        return u.inv(tid, "BAD_QTY")
                    qty += int(val)
                elif tag == "MOA":
                    if len(parts) < 2 or ":" not in parts[1]:
                        return u.inv(tid, "BAD_MOA")
                    val = parts[1].split(":", 1)[1]
                    if "." in val:
                        sp = val.split(".")
                        if len(sp) != 2 or not u.digits(sp[0]) or not u.digits(sp[1]) or len(sp[0]) > 15 or len(sp[1]) > 2:
                            return u.inv(tid, "BAD_MOA")
                        moa += int(sp[0]) * 100 + int(sp[1].ljust(2, "0"))
                    else:
                        if not u.digits(val) or len(val) > 15:
                            return u.inv(tid, "BAD_MOA")
                        moa += int(val) * 100
                else:
                    return u.inv(tid, "BAD_TAG")
        if open_msg or msgs == 0:
            return u.inv(tid, "BAD_MESSAGE")
        if qty * up != moa:
            return u.inv(tid, "MOA_TIE")
        return {"task_id": tid, "status": "valid", "message_count": msgs, "segment_total": len(segs),
                "lin_count": lin, "qty_total": qty, "moa_cents": moa}

    def ck_eol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("forecast", "redesign_year", "stock_qty", "open_po_qty", "scrap_pct")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        fc = d["forecast"]
        if type(fc) is not list or len(fc) == 0:
            return u.inv(tid, "BAD_FORECAST")

        def okint(v, lo, hi):
            return type(v) is int and lo <= v <= hi

        vals = []
        for k, lo, hi in (("redesign_year", 1900, 2200), ("stock_qty", 0, 1000000000000000),
                          ("open_po_qty", 0, 1000000000000000), ("scrap_pct", 0, 1000)):
            if not okint(d[k], lo, hi):
                return u.inv(tid, "BAD_NUMBER")
            vals.append(d[k])
        ry, st, po, sp = vals
        seen = set()
        demand = 0
        for idx in range(len(fc)):
            it = fc[idx]
            if type(it) is not dict:
                return u.inv(tid, "BAD_FORECAST")
            y, q = it.get("year"), it.get("qty")
            if not okint(y, 1900, 2200) or not okint(q, 0, 1000000000000000):
                return u.inv(tid, "BAD_FORECAST")
            if y in seen:
                return u.inv(tid, "DUP_YEAR")
            seen.add(y)
            if y <= ry:
                demand += int(q)
        net = demand - st - po
        if net < 0:
            net = 0
        return {"task_id": tid, "status": "valid", "horizon_demand": demand, "net_demand": net,
                "ltb_qty": u.div_he(net * (100 + sp), 100)}

    def ck_epcis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("times", "biz", "fac", "epc", "parent")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        for k in req:
            v = d[k]
            if type(v) is not list or len(v) == 0:
                return u.inv(tid, "BAD_LISTS")
        n = len(d["times"])
        for k in req:
            if len(d[k]) != n:
                return u.inv(tid, "BAD_LISTS")
        for k in req:
            for x in d[k]:
                if type(x) is not str:
                    return u.inv(tid, "BAD_LISTS")
        times, biz, fac, epc, parent = d["times"], d["biz"], d["fac"], d["epc"], d["parent"]
        allowed = ("urn:cbv:shipping", "urn:cbv:receiving", "urn:cbv:commissioning")
        last = None
        for t in times:
            dt = u.parse_date(t)
            if dt is None:
                return u.inv(tid, "BAD_TIME")
            if last is not None and dt < last:
                return u.inv(tid, "NON_MONOTONIC")
            last = dt
        for b in biz:
            if b not in allowed:
                return u.inv(tid, "BAD_BIZSTEP")
        for e in epc:
            if len(e) == 0:
                return u.inv(tid, "BAD_EPC")
        if len(set(epc)) != n:
            return u.inv(tid, "DUP_EPC")
        seen = set(epc)
        for i in range(n):
            if len(fac[i]) == 0:
                return u.inv(tid, "BAD_FACILITY")
            p = parent[i]
            if len(p) != 0:
                if p == epc[i] or p not in seen or epc.index(p) >= i:
                    return u.inv(tid, "BAD_PARENT")
        handoffs = 0
        for i in range(1, n):
            if fac[i] != fac[i - 1]:
                if parent[i] != epc[i - 1]:
                    return u.inv(tid, "HANDOFF_GAP")
                handoffs += 1
        return {"task_id": tid, "status": "valid", "event_count": n, "epc_count": n, "handoffs": handoffs}

    def ck_erg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("un", "spill", "time")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        tbl = {
            "UN1090": ("127", (50, 100), (50, 100), (300, 800), (500, 1000)),
            "UN1203": ("128", (50, 100), (50, 100), (300, 800), (500, 1000)),
            "UN1017": ("124", (60, 200), (100, 300), (500, 1500), (1000, 3000)),
        }
        un, spill, tm = d["un"], d["spill"], d["time"]
        if type(un) is not str or len(un) == 0 or len(un) > 16:
            return u.inv(tid, "BAD_UN")
        k = un.strip().upper()
        if k not in tbl:
            return u.inv(tid, "UNKNOWN_UN")
        if type(spill) is not str or spill not in ("small", "large"):
            return u.inv(tid, "BAD_SPILL")
        if type(tm) is not str or tm not in ("day", "night"):
            return u.inv(tid, "BAD_TIME")
        guide, si, se, li, le = tbl[k]
        idx = 0 if tm == "day" else 1
        iso = si[idx] if spill == "small" else li[idx]
        evac = se[idx] if spill == "small" else le[idx]
        if iso < 0 or evac < 0 or iso > 100000 or evac > 100000:
            return u.inv(tid, "DIST_BOUND")
        return {"task_id": tid, "status": "valid", "guide": guide, "isolation_m": iso, "evacuation_m": evac}

    def ck_cbam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "quarter" not in d or d["quarter"] is None or d["quarter"] == "":
            return u.need(tid, ["quarter"])
        q = d["quarter"]
        if type(q) is not str or len(q) > 16:
            return u.inv(tid, "BAD_QUARTER")
        has_j = "imports" in d and d["imports"] is not None
        has_c = "imports_csv" in d and d["imports_csv"] not in (None, "")
        if not has_j and not has_c:
            return u.need(tid, ["imports", "imports_csv"])
        if has_j and has_c:
            return u.inv(tid, "AMBIGUOUS_IMPORTS")
        factors = {"720851": (1800, 300), "760110": (1600, 400), "720712": (1700, 350)}
        rows = []
        if has_c:
            raw = d["imports_csv"]
            if type(raw) is not str:
                return u.inv(tid, "BAD_CSV")
            parsed = u.parse_csv(raw, ("cn_code", "mass_kg", "precursor_kg"))
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "BAD_CSV")
            for row in parsed:
                if type(row) is not list or len(row) != 3:
                    return u.inv(tid, "BAD_CSV")
                cn = row[0]
                if type(cn) is not str or len(cn) != 6 or not u.digits(cn):
                    return u.inv(tid, "BAD_CN")
                m = u.csv_int(row[1], 0, 1000000000)
                p = u.csv_int(row[2], 0, 1000000000)
                if m is None or p is None:
                    return u.inv(tid, "BAD_NUM")
                rows.append((cn, m, p))
        else:
            imp = d["imports"]
            if type(imp) is not list or len(imp) == 0:
                return u.inv(tid, "BAD_IMPORTS")
            for it in imp:
                if type(it) is not dict:
                    return u.inv(tid, "BAD_IMPORTS")
                cn = it.get("cn_code")
                if type(cn) is not str or len(cn) != 6 or not u.digits(cn):
                    return u.inv(tid, "BAD_CN")
                m, p = it.get("mass_kg"), it.get("precursor_kg")
                if type(m) is not int or m < 0 or m > 1000000000:
                    return u.inv(tid, "BAD_NUM")
                if type(p) is not int or p < 0 or p > 1000000000:
                    return u.inv(tid, "BAD_NUM")
                rows.append((cn, m, p))
        total_m = total_p = num_d = num_i = 0
        for cn, m, p in rows:
            if cn not in factors:
                return u.inv(tid, "UNKNOWN_CN")
            if p > m:
                return u.inv(tid, "PRECURSOR_BALANCE")
            a, b = factors[cn]
            total_m += m
            total_p += p
            num_d += m * a
            num_i += m * b
        return {"task_id": tid, "status": "valid", "quarter": q, "row_count": len(rows),
                "total_mass_kg": total_m, "precursor_kg": total_p, "direct_tco2e": u.div_he(num_d, 1000000),
                "indirect_tco2e": u.div_he(num_i, 1000000), "total_tco2e": u.div_he(num_d + num_i, 1000000)}

    CHECK_FNS = {
        "mfg-edifact-desadv-invoic-tie": ck_edifact,
        "mfg-eol-ltb-bridge-buy-calc": ck_eol,
        "mfg-epcis-20-trace-chain-qa": ck_epcis,
        "mfg-erg-isolation-distance-map": ck_erg,
        "mfg-eu-cbam-embedded-carbon": ck_cbam,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_hs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_fields = []
        for k in ("finished_hs", "shift_digits", "max_non_orig_pct", "components"):
            if d.get(k) is None:
                need_fields.append(k)
        if need_fields:
            return u.need(tid, sorted(need_fields))
        fin = u.str_id(d.get("finished_hs"))
        dig = u.int_in(d.get("shift_digits"), 4, 6)
        maxp = u.int_in(d.get("max_non_orig_pct"), 0, 100)
        items = d.get("components")
        if fin is None or len(fin) != 6 or not u.digits(fin):
            return u.inv(tid, "bad_input")
        if dig is None or (dig != 4 and dig != 6) or maxp is None:
            return u.inv(tid, "bad_input")
        if not isinstance(items, list) or not (1 <= len(items) <= 50):
            return u.inv(tid, "bad_input")
        tot = 0
        non = 0
        ok_shift = True
        for item in items:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            code = u.str_id(item.get("hs"))
            origin = item.get("orig")
            amount = u.int_in(item.get("val"), 0, 10 ** 12)
            if code is None or len(code) != 6 or not u.digits(code):
                return u.inv(tid, "bad_input")
            if type(origin) is not bool or amount is None:
                return u.inv(tid, "bad_input")
            tot += amount
            if origin is False:
                non += amount
                if dig == 4:
                    ok_shift = ok_shift and (code[:4] != fin[:4])
                else:
                    ok_shift = ok_shift and (code != fin)
        if tot <= 0:
            return u.inv(tid, "bad_input")
        bp = u.div_he(non * 10000, tot)
        cap = bp <= maxp * 100
        return {
            "task_id": tid, "status": "valid",
            "shift_ok": ok_shift, "value_cap_ok": cap,
            "non_orig_pct_bp": bp, "non_orig_value": non,
            "total_value": tot, "all_ok": ok_shift and cap,
        }

    def fn_check_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("stops", "cube_cap", "battery_wh", "wh_per_mi", "soc_start_pct", "temp_c"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        stops = d.get("stops")
        cube_cap = u.int_in(d.get("cube_cap"), 1, 10 ** 9)
        battery = u.int_in(d.get("battery_wh"), 1, 10 ** 9)
        per_mi = u.int_in(d.get("wh_per_mi"), 1, 10 ** 6)
        start_soc = u.int_in(d.get("soc_start_pct"), 0, 100)
        temperature = u.int_in(d.get("temp_c"), -40, 60)
        if cube_cap is None or battery is None or per_mi is None or start_soc is None or temperature is None:
            return u.inv(tid, "bad_input")
        if not isinstance(stops, list) or not (1 <= len(stops) <= 50):
            return u.inv(tid, "bad_input")
        clock = 480
        time_ok = True
        miles = 0
        cube = 0
        for s in stops:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_input")
            seg = u.int_in(s.get("d"), 1, 10 ** 6)
            ws = u.int_in(s.get("ws"), 0, 100000)
            we = u.int_in(s.get("we"), 0, 100000)
            c = u.int_in(s.get("c"), 0, 10 ** 6)
            if seg is None or ws is None or we is None or c is None or ws > we:
                return u.inv(tid, "bad_input")
            miles += seg
            cube += c
            arrive = clock + 2 * seg
            begin = arrive if arrive > ws else ws
            if begin > we:
                time_ok = False
            clock = begin + 5
        if temperature >= 20:
            derate = 0
        else:
            derate = (20 - temperature) * 2
            if derate > 40:
                derate = 40
        effective = u.div_he(per_mi * (100 + derate), 100)
        cube_ok = cube <= cube_cap
        available = u.div_he(battery * start_soc, 100)
        left = available - effective * miles
        soc_ok = left * 100 >= 15 * battery
        pct = u.div_he(left * 100, battery)
        return {
            "task_id": tid, "status": "valid",
            "derate_pct": derate, "eff_wh_per_mi": effective,
            "total_mi": miles, "total_cube": cube,
            "time_ok": time_ok, "cube_ok": cube_ok, "soc_ok": soc_ok,
            "feasible": time_ok and cube_ok and soc_ok,
            "arrival_soc_pct": pct,
        }

    def fn_check_fefo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if d.get("as_of") is None:
            missing.append("as_of")
        if d.get("orders") is None:
            missing.append("orders")
        use_csv = d.get("lots_csv") is not None
        use_json = d.get("lots") is not None
        if not use_csv and not use_json:
            missing.append("lots")
        if missing:
            return u.need(tid, sorted(missing))
        day0 = u.parse_date(d.get("as_of"))
        raw_orders = d.get("orders")
        if day0 is None or not isinstance(raw_orders, list) or not (1 <= len(raw_orders) <= 50):
            return u.inv(tid, "bad_input")
        order_rows = []
        for o in raw_orders:
            if not isinstance(o, dict):
                return u.inv(tid, "bad_input")
            sku = u.str_id(o.get("sku"))
            qty = u.int_in(o.get("qty"), 1, 10 ** 9)
            days = u.int_in(o.get("min_days"), 0, 3650)
            if sku is None or qty is None or days is None:
                return u.inv(tid, "bad_input")
            order_rows.append((sku, qty, days))
        lot_rows = []
        if use_csv:
            raw = d.get("lots_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("lot", "sku", "exp", "qty"), max_rows=50)
            if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                lot = u.str_id(row[0])
                sku = u.str_id(row[1])
                exp = u.parse_date(row[2])
                q = u.csv_int(row[3], 1, 10 ** 9)
                if lot is None or sku is None or exp is None or q is None:
                    return u.inv(tid, "bad_input")
                lot_rows.append([lot, sku, exp, q])
        else:
            src = d.get("lots")
            if not isinstance(src, list) or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_input")
            for row in src:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                lot = u.str_id(row.get("lot"))
                sku = u.str_id(row.get("sku"))
                exp = u.parse_date(row.get("exp"))
                q = u.int_in(row.get("qty"), 1, 10 ** 9)
                if lot is None or sku is None or exp is None or q is None:
                    return u.inv(tid, "bad_input")
                lot_rows.append([lot, sku, exp, q])
        remain = [x[3] for x in lot_rows]
        order = sorted(range(len(lot_rows)), key=lambda j: (lot_rows[j][2], lot_rows[j][0]))
        result_picks = []
        total_alloc = 0
        total_unfilled = 0
        total_ordered = 0
        for sku, qty, min_days in order_rows:
            total_ordered += qty
            todo = qty
            for j in order:
                if todo == 0:
                    break
                if lot_rows[j][1] != sku or remain[j] == 0:
                    continue
                if (lot_rows[j][2] - day0).days < min_days:
                    continue
                used = todo if todo < remain[j] else remain[j]
                if used > 0:
                    result_picks.append({"lot": lot_rows[j][0], "qty": used})
                    remain[j] -= used
                    todo -= used
                    total_alloc += used
            total_unfilled += todo
        lot_total = 0
        for x in lot_rows:
            lot_total += x[3]
        left_total = lot_total - total_alloc
        pick_sum = 0
        for p in result_picks:
            pick_sum += p["qty"]
        conserved = (total_alloc + left_total == lot_total) and (pick_sum == total_alloc)
        return {
            "task_id": tid, "status": "valid",
            "fully_allocated": total_unfilled == 0, "allocated_qty": total_alloc,
            "ordered_qty": total_ordered, "unfilled_qty": total_unfilled,
            "total_lot_qty": lot_total, "remaining_qty": left_total,
            "conservation_ok": conserved, "picks": result_picks,
        }

    def fn_check_fill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("sku", "mu", "sigma", "qty", "safety_stock"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        sku = u.str_id(d.get("sku"))
        mu = u.int_in(d.get("mu"), 0, 10 ** 9)
        sigma = u.int_in(d.get("sigma"), 1, 10 ** 9)
        qty = u.int_in(d.get("qty"), 1, 10 ** 9)
        safety = u.int_in(d.get("safety_stock"), 0, 10 ** 9)
        if sku is None or mu is None or sigma is None or qty is None or safety is None:
            return u.inv(tid, "bad_input")
        table = (398942, 350935, 306895, 266761, 230439, 197797, 168673, 142879,
                 120207, 100431, 83315, 68620, 56102, 45528, 36668, 29307, 23242,
                 18288, 14276, 11054, 8491, 6468, 4887, 3662, 2720, 2004, 1464,
                 1060, 761, 542, 382, 267, 185, 127, 87, 58, 39, 26, 17, 11, 7)

        def eval_l(z):
            if z <= 0:
                return table[0]
            if z >= 4000:
                return table[40]
            idx = z // 100
            frac = z % 100
            lo = table[idx]
            if frac == 0:
                return lo
            hi = table[idx + 1]
            return lo - u.div_he((lo - hi) * frac, 100)

        z_milli = u.div_he(safety * 1000, sigma)
        lval = eval_l(z_milli)
        ebo = u.div_he(sigma * lval, 1000000)
        fill = 10000 - u.div_he(ebo * 10000, qty)
        if fill < 0:
            fill = 0
        elif fill > 10000:
            fill = 10000

        def solve_safety(target_bp):
            limit = qty * (10000 - target_bp) * 1000000
            z = 0
            while z <= 6000:
                lv = eval_l(z)
                if sigma * lv * 10000 <= limit:
                    break
                z += 10
            if z > 6000:
                z = 6000
            return (z * sigma + 999) // 1000

        s98 = solve_safety(9800)
        s99 = solve_safety(9900)
        return {
            "task_id": tid, "status": "valid",
            "z_milli": z_milli, "l_micro": lval, "ebo_units": ebo,
            "fill_rate_bp": fill,
            "safety_98": s98, "safety_99": s99,
            "reorder_98": mu + s98, "reorder_99": mu + s99,
        }

    def fn_check_fleet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("trips") is None and d.get("trips_csv") is None:
            return u.need(tid, ["trips"])
        rows = []
        if d.get("trips_csv") is not None:
            raw = d.get("trips_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("truck", "status", "start_odo", "end_odo", "revenue_cents"), max_rows=50)
            if not isinstance(parsed, list) or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                truck = u.str_id(row[0])
                status = row[1]
                a = u.csv_int(row[2], 0, 10 ** 9)
                b = u.csv_int(row[3], 0, 10 ** 9)
                rev = u.csv_int(row[4], 0, 10 ** 12)
                if truck is None or status not in ("empty", "loaded"):
                    return u.inv(tid, "bad_input")
                if a is None or b is None or rev is None or b <= a:
                    return u.inv(tid, "bad_input")
                rows.append((truck, status, a, b, rev))
        else:
            src = d.get("trips")
            if not isinstance(src, list) or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_input")
            for row in src:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                truck = u.str_id(row.get("truck"))
                status = row.get("status")
                a = u.int_in(row.get("start_odo"), 0, 10 ** 9)
                b = u.int_in(row.get("end_odo"), 0, 10 ** 9)
                rev = u.int_in(row.get("revenue_cents"), 0, 10 ** 12)
                if truck is None or not isinstance(status, str) or status not in ("empty", "loaded"):
                    return u.inv(tid, "bad_input")
                if a is None or b is None or rev is None or b <= a:
                    return u.inv(tid, "bad_input")
                rows.append((truck, status, a, b, rev))
        grouped = sorted(rows, key=lambda x: (x[0], x[2], x[3]))
        ok_cont = True
        last_truck = None
        last_end = None
        for r in grouped:
            if r[0] == last_truck:
                if r[2] != last_end:
                    ok_cont = False
            last_truck = r[0]
            last_end = r[3]
        e_miles = 0
        l_miles = 0
        loaded_rev = 0
        for r in rows:
            dist = r[3] - r[2]
            if r[1] == "empty":
                e_miles += dist
            else:
                l_miles += dist
                loaded_rev += r[4]
        total_miles = e_miles + l_miles
        dh = u.div_he(e_miles * 10000, total_miles)
        rpm = u.div_he(loaded_rev * 10, l_miles) if l_miles > 0 else 0
        return {
            "task_id": tid, "status": "valid",
            "continuity_ok": ok_cont, "total_miles": total_miles,
            "empty_miles": e_miles, "loaded_miles": l_miles,
            "deadhead_pct_bp": dh, "loaded_rpm_milli_usd": rpm,
        }

    CHECK_FNS = {
        "mfg-eur1-hs-tariff-shift-check": fn_check_hs,
        "mfg-ev-van-lastmile-range-plan": fn_check_ev,
        "mfg-fefo-lot-pick-allocation": fn_check_fefo,
        "mfg-fillrate-type2-service-calc": fn_check_fill,
        "mfg-fleet-deadhead-rpm-rollup": fn_check_fleet,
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
