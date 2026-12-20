#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-edi-846-inventory-advice."""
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
  "mfg-edi-846-inventory-advice": "mfg-edi-846-inventory-advice",
  "mfg-edi-852-pos-activity-tie": "mfg-edi-852-pos-activity-tie",
  "mfg-edi-855-po-ack-variance": "mfg-edi-855-po-ack-variance",
  "mfg-edi-856-asn-hl-tree-qa": "mfg-edi-856-asn-hl-tree-qa",
  "mfg-edi-860-po-change-delta": "mfg-edi-860-po-change-delta",
  "mfg-pallet-rack-beam-load-qa": "mfg-pallet-rack-beam-load-qa",
  "mfg-pallet-tihi-overhang-opt": "mfg-pallet-tihi-overhang-opt",
  "mfg-parcel-dim-oversize-audit": "mfg-parcel-dim-oversize-audit",
  "mfg-parcel-multi-carrier-shop": "mfg-parcel-multi-carrier-shop",
  "mfg-port-dual-turn-gate-opt": "mfg-port-dual-turn-gate-opt"
}
REQ_FIELDS = {
  "mfg-edi-846-inventory-advice": [
    "items"
  ],
  "mfg-edi-852-pos-activity-tie": [
    "recs"
  ],
  "mfg-edi-855-po-ack-variance": [
    "po",
    "ack",
    "se"
  ],
  "mfg-edi-856-asn-hl-tree-qa": [
    "nodes",
    "packs",
    "po"
  ],
  "mfg-edi-860-po-change-delta": [
    "base",
    "chg",
    "tot"
  ],
  "mfg-pallet-rack-beam-load-qa": [
    "beams",
    "upright_cap"
  ],
  "mfg-pallet-tihi-overhang-opt": [
    "carton_l",
    "carton_w",
    "carton_h",
    "qty",
    "overhang"
  ],
  "mfg-parcel-dim-oversize-audit": [
    "l",
    "w",
    "h",
    "weight_oz",
    "divisor",
    "invoice_dim_oz",
    "invoice_ahs",
    "invoice_os"
  ],
  "mfg-parcel-multi-carrier-shop": [
    "l",
    "w",
    "h",
    "weight_oz",
    "zone",
    "sla_days"
  ],
  "mfg-port-dual-turn-gate-opt": [
    "ssl",
    "term",
    "hos",
    "stops"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-edi-846-inventory-advice": [
    "items",
    "items_csv"
  ],
  "mfg-edi-852-pos-activity-tie": [
    "recs"
  ],
  "mfg-edi-855-po-ack-variance": [
    "ack",
    "po",
    "se"
  ],
  "mfg-edi-856-asn-hl-tree-qa": [
    "nodes",
    "packs",
    "po"
  ],
  "mfg-edi-860-po-change-delta": [
    "base",
    "chg",
    "tot"
  ],
  "mfg-pallet-rack-beam-load-qa": [
    "beams",
    "upright_cap"
  ],
  "mfg-pallet-tihi-overhang-opt": [
    "carton_h",
    "carton_l",
    "carton_w",
    "overhang",
    "qty"
  ],
  "mfg-parcel-dim-oversize-audit": [
    "divisor",
    "h",
    "invoice_ahs",
    "invoice_dim_oz",
    "invoice_os",
    "l",
    "w",
    "weight_oz"
  ],
  "mfg-parcel-multi-carrier-shop": [
    "h",
    "l",
    "sla_days",
    "w",
    "weight_oz",
    "zone"
  ],
  "mfg-port-dual-turn-gate-opt": [
    "hos",
    "ssl",
    "stops",
    "term"
  ]
}.items()}
CSV_MODES = {
  "mfg-edi-846-inventory-advice": [
    "items",
    "items_csv"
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

    def check_846(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        raw_csv = d.get("items_csv")
        raw_items = d.get("items")
        if raw_csv is None and raw_items is None:
            return u.need(tid, ["items"])
        parsed = []
        if raw_csv is not None:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "bad_type")
            rr = u.parse_csv(raw_csv, ("f", "s", "q", "n"), max_rows=50)
            if rr is None:
                return u.inv(tid, "bad_csv")
            if len(rr) > 0 and list(rr[0]) == ["f", "s", "q", "n"]:
                rr = rr[1:]
            if len(rr) > 50:
                return u.inv(tid, "too_many_rows")
            for cell in rr:
                if not isinstance(cell, list) or len(cell) != 4:
                    return u.inv(tid, "bad_csv")
                fac = u.str_id(cell[0], 80)
                sku = u.str_id(cell[1], 80)
                qual = cell[2] if isinstance(cell[2], str) else ""
                qty = u.csv_int(cell[3], -1000000, 1000000)
                if fac is None or sku is None or qty is None or qual not in ("33", "99", "38"):
                    return u.inv(tid, "bad_row")
                parsed.append((fac, sku, qual, qty))
        else:
            if not isinstance(raw_items, list):
                return u.inv(tid, "bad_type")
            if len(raw_items) > 50:
                return u.inv(tid, "too_many_rows")
            for obj in raw_items:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_row")
                fac = u.str_id(obj.get("f"), 80)
                sku = u.str_id(obj.get("s"), 80)
                qual = obj.get("q")
                qty = u.int_in(obj.get("n"), -1000000, 1000000)
                if fac is None or sku is None or qty is None or qual not in ("33", "99", "38"):
                    return u.inv(tid, "bad_row")
                parsed.append((fac, sku, qual, qty))
        if len(parsed) == 0:
            return u.inv(tid, "empty_rows")
        names = {"33": "atp", "99": "on_hand", "38": "committed"}
        out_rows = []
        counts = {}
        neg_keys = set()
        for fac, sku, qual, qty in parsed:
            out_rows.append({"facility": fac, "sku": sku, "qty_type": names[qual], "qty": qty})
            kk = fac + "/" + sku
            counts[kk] = counts.get(kk, 0) + 1
            if qual == "33" and qty < 0:
                neg_keys.add(kk)
        out_rows.sort(key=lambda z: (z["facility"], z["sku"], z["qty_type"], z["qty"]))
        duplicates = sorted([kk for kk, cc in counts.items() if cc > 1])
        negative = sorted(list(neg_keys))
        return {"task_id": tid, "status": "valid", "count": len(out_rows), "rows": out_rows, "duplicates": duplicates, "negative_atp": negative}

    def check_852(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        recs = d.get("recs")
        if recs is None:
            return u.need(tid, ["recs"])
        if not isinstance(recs, list):
            return u.inv(tid, "bad_type")
        if len(recs) == 0:
            return u.inv(tid, "empty_recs")
        if len(recs) > 100:
            return u.inv(tid, "too_many_recs")
        mismatches = []
        for row in recs:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_record")
            loc = u.str_id(row.get("loc"), 80)
            sku = u.str_id(row.get("sku"), 80)
            begin = u.int_in(row.get("b"), -100000000, 100000000)
            recv = u.int_in(row.get("r"), -100000000, 100000000)
            sales = u.int_in(row.get("x"), -100000000, 100000000)
            rets = u.int_in(row.get("t"), -100000000, 100000000)
            ending = u.int_in(row.get("e"), -100000000, 100000000)
            if loc is None or sku is None or begin is None or recv is None or sales is None or rets is None or ending is None:
                return u.inv(tid, "bad_record")
            calc = begin + recv - sales - rets
            if calc != ending:
                mismatches.append({"location": loc, "sku": sku, "expected": calc, "ending": ending})
        mismatches.sort(key=lambda m: (m["location"], m["sku"], m["expected"], m["ending"]))
        return {"task_id": tid, "status": "valid", "checked": len(recs), "balanced": len(mismatches) == 0, "mismatches": mismatches}

    def check_855(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("po", "ack", "se") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        po_list = d.get("po")
        ack_list = d.get("ack")
        if not isinstance(po_list, list) or not isinstance(ack_list, list):
            return u.inv(tid, "bad_type")
        se = u.int_in(d.get("se"), 0, 100000)
        if se is None:
            return u.inv(tid, "bad_se")
        if se != len(ack_list):
            return u.inv(tid, "se_mismatch")
        if len(po_list) == 0:
            return u.inv(tid, "empty_po")
        if len(po_list) > 200 or len(ack_list) > 200:
            return u.inv(tid, "too_many")
        base = {}
        for obj in po_list:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_row")
            line = u.int_in(obj.get("ln"), 1, 1000000)
            qty = u.int_in(obj.get("q"), 0, 100000000)
            price = u.int_in(obj.get("p"), 0, 100000000)
            if line is None or qty is None or price is None:
                return u.inv(tid, "bad_row")
            if line in base:
                return u.inv(tid, "dup_line")
            base[line] = (qty, price)
        acked = {}
        for obj in ack_list:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_row")
            line = u.int_in(obj.get("ln"), 1, 1000000)
            qty = u.int_in(obj.get("q"), 0, 100000000)
            price = u.int_in(obj.get("p"), 0, 100000000)
            if line is None or qty is None or price is None:
                return u.inv(tid, "bad_row")
            if line in acked:
                return u.inv(tid, "dup_line")
            raw_date = obj.get("bd")
            date_s = None
            if raw_date is not None and raw_date != "":
                parsed_dt = u.parse_date(raw_date)
                if parsed_dt is None:
                    return u.inv(tid, "bad_date")
                date_s = parsed_dt.isoformat()
            acked[line] = (qty, price, date_s)
        both = sorted([k for k in base if k in acked])
        qty_cuts = []
        price_variances = []
        for line in both:
            pq, pp = base[line]
            aq, ap, _bd = acked[line]
            if aq < pq:
                qty_cuts.append({"line": line, "po_qty": pq, "ack_qty": aq, "cut": pq - aq})
            if ap != pp:
                price_variances.append({"line": line, "po_price_cents": pp, "ack_price_cents": ap, "delta_cents": ap - pp})
        backorders = []
        for line in sorted(acked.keys()):
            dstr = acked[line][2]
            if dstr is not None:
                backorders.append({"line": line, "date": dstr})
        po_only = sorted([k for k in base if k not in acked])
        ack_only = sorted([k for k in acked if k not in base])
        tot_po_q = sum(v[0] for v in base.values())
        tot_ack_q = sum(v[0] for v in acked.values())
        tot_po_c = sum(v[0] * v[1] for v in base.values())
        tot_ack_c = sum(v[0] * v[1] for v in acked.values())
        return {"task_id": tid, "status": "valid", "se": se, "line_count": len(ack_list), "qty_cuts": qty_cuts, "backorders": backorders, "price_variances": price_variances, "missing_lines": po_only, "extra_lines": ack_only, "total_po_qty": tot_po_q, "total_ack_qty": tot_ack_q, "total_po_cents": tot_po_c, "total_ack_cents": tot_ack_c}

    def check_856(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in ("nodes", "packs", "po") if k not in d or d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        nodes = d.get("nodes")
        packs = d.get("packs")
        if not isinstance(nodes, list) or not isinstance(packs, list):
            return u.inv(tid, "bad_type")
        po = u.int_in(d.get("po"), 0, 1000000000)
        if po is None:
            return u.inv(tid, "bad_type")
        if len(nodes) == 0:
            return u.inv(tid, "empty_nodes")
        if len(nodes) > 1000 or len(packs) > 1000:
            return u.inv(tid, "too_many")
        table = {}
        for obj in nodes:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_node")
            nid = u.int_in(obj.get("id"), 1, 1000000)
            par = u.int_in(obj.get("par"), 0, 1000000)
            level = obj.get("lv")
            if nid is None or par is None or level not in ("S", "O", "T", "I", "P"):
                return u.inv(tid, "bad_node")
            if nid in table:
                return u.inv(tid, "dup_node")
            table[nid] = (par, level)
        root_ids = [nid for nid in table if table[nid][0] == 0]
        if len(root_ids) != 1 or table[root_ids[0]][1] != "S":
            return u.inv(tid, "bad_root")
        for nid in table:
            par = table[nid][0]
            if par != 0 and par not in table:
                return u.inv(tid, "bad_parent")
        for start in table:
            visited = set()
            node = start
            while node != 0:
                if node in visited:
                    return u.inv(tid, "cycle")
                visited.add(node)
                node = table[node][0]
        packed_qty = 0
        bad_list = []
        for pk in packs:
            if not isinstance(pk, dict):
                return u.inv(tid, "bad_pack")
            par = u.int_in(pk.get("par"), 1, 1000000)
            qty = u.int_in(pk.get("q"), 0, 1000000000)
            if par is None or qty is None or par not in table:
                return u.inv(tid, "bad_pack")
            code = pk.get("sscc")
            if not isinstance(code, str) or len(code) != 18:
                return u.inv(tid, "bad_sscc")
            good_digits = True
            for ch in code:
                if ch not in "0123456789":
                    good_digits = False
                    break
            if not good_digits:
                return u.inv(tid, "bad_sscc")
            packed_qty += qty
            ssum = 0
            for pos in range(17):
                mult = 3 if pos % 2 == 0 else 1
                ssum += (ord(code[16 - pos]) - 48) * mult
            digit = (10 - (ssum % 10)) % 10
            if digit != (ord(code[17]) - 48):
                bad_list.append(code)
        bad_list.sort()
        return {"task_id": tid, "status": "valid", "node_count": len(nodes), "root_id": root_ids[0], "pack_count": len(packs), "po_qty": po, "packed_qty": packed_qty, "qty_ok": packed_qty == po, "bad_sscc": bad_list, "sscc_ok": len(bad_list) == 0}

    def check_860(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in ("base", "chg", "tot") if k not in d or d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        base_list = d.get("base")
        chg_list = d.get("chg")
        if not isinstance(base_list, list) or not isinstance(chg_list, list):
            return u.inv(tid, "bad_type")
        expected = u.int_in(d.get("tot"), 0, 1000000000000000000)
        if expected is None:
            return u.inv(tid, "bad_type")
        if len(base_list) == 0:
            return u.inv(tid, "empty_base")
        if len(base_list) > 100 or len(chg_list) > 100:
            return u.inv(tid, "too_many")
        order = {}
        for obj in base_list:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_row")
            line = u.int_in(obj.get("ln"), 1, 1000000)
            qty = u.int_in(obj.get("q"), 0, 1000000000)
            price = u.int_in(obj.get("p"), 0, 1000000000)
            if line is None or qty is None or price is None:
                return u.inv(tid, "bad_row")
            if line in order:
                return u.inv(tid, "dup_line")
            order[line] = (qty, price)
        added_ids = []
        cancelled_ids = []
        for obj in chg_list:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_change")
            line = u.int_in(obj.get("ln"), 1, 1000000)
            action = obj.get("c")
            if line is None or action not in ("AI", "CA", "QD", "PC"):
                return u.inv(tid, "bad_change")
            if action == "AI":
                if line in order:
                    return u.inv(tid, "line_exists")
                qty = u.int_in(obj.get("q"), 0, 1000000000)
                price = u.int_in(obj.get("p"), 0, 1000000000)
                if qty is None or price is None:
                    return u.inv(tid, "bad_change")
                order[line] = (qty, price)
                added_ids.append(line)
            elif action == "CA":
                if line not in order:
                    return u.inv(tid, "missing_line")
                del order[line]
                cancelled_ids.append(line)
            elif action == "QD":
                if line not in order:
                    return u.inv(tid, "missing_line")
                qty = u.int_in(obj.get("q"), 0, 1000000000)
                if qty is None:
                    return u.inv(tid, "bad_change")
                prev_q, prev_p = order[line]
                if qty > prev_q:
                    return u.inv(tid, "not_decrease")
                order[line] = (qty, prev_p)
            else:
                if line not in order:
                    return u.inv(tid, "missing_line")
                price = u.int_in(obj.get("p"), 0, 1000000000)
                if price is None:
                    return u.inv(tid, "bad_change")
                prev_q, prev_p = order[line]
                order[line] = (prev_q, price)
        out_lines = []
        calc_total = 0
        for line in sorted(order.keys()):
            qty, price = order[line]
            ext = qty * price
            calc_total += ext
            out_lines.append({"line": line, "qty": qty, "price_cents": price, "ext_cents": ext})
        return {"task_id": tid, "status": "valid", "lines": out_lines, "added": sorted(added_ids), "cancelled": sorted(cancelled_ids), "total_cents": calc_total, "expected_total_cents": expected, "total_ok": calc_total == expected}

    CHECK_FNS = {
        "mfg-edi-846-inventory-advice": check_846,
        "mfg-edi-852-pos-activity-tie": check_852,
        "mfg-edi-855-po-ack-variance": check_855,
        "mfg-edi-856-asn-hl-tree-qa": check_856,
        "mfg-edi-860-po-change-delta": check_860,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_rack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_rack")
        need = [k for k in ("beams", "upright_cap") if k not in d]
        if need:
            return u.need(tid, need)
        for k in d:
            if k != "beams" and k != "upright_cap":
                return u.inv(tid, "bad_rack")
        limit = u.int_in(d["upright_cap"], 1, 500000)
        rows = d["beams"]
        if limit is None or not isinstance(rows, list) or len(rows) < 1 or len(rows) > 16:
            return u.inv(tid, "bad_rack")
        parsed = []
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_rack")
            for k in row:
                if k not in ("col", "left", "right", "cap"):
                    return u.inv(tid, "bad_rack")
            for k in ("col", "left", "right", "cap"):
                if k not in row:
                    return u.inv(tid, "bad_rack")
            col = u.int_in(row["col"], 1, 50)
            lw = u.int_in(row["left"], 0, 50000)
            rw = u.int_in(row["right"], 0, 50000)
            pc = u.int_in(row["cap"], 1, 200000)
            if None in (col, lw, rw, pc):
                return u.inv(tid, "bad_rack")
            parsed.append((col, lw, rw, pc))
        totals = {}
        bad_bays = []
        pair_ok = True
        for idx, (col, lw, rw, pc) in enumerate(parsed):
            if lw + rw > pc:
                pair_ok = False
                bad_bays.append(idx + 1)
            totals[col] = totals.get(col, 0) + lw + rw
        bad_cols = sorted(c for c in totals if totals[c] > limit)
        peak = max(totals.values()) if totals else 0
        col_ok = len(bad_cols) == 0
        return {"task_id": tid, "status": "valid", "bay_count": len(parsed), "pair_ok": pair_ok,
                "column_ok": col_ok, "overloaded_bays": bad_bays, "overloaded_columns": bad_cols,
                "max_column_load": peak, "compliant": pair_ok and col_ok}

    def fn_check_tihi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_carton")
        need = [k for k in ("carton_l", "carton_w", "carton_h", "qty", "overhang") if k not in d]
        if need:
            return u.need(tid, need)
        for k in d:
            if k not in ("carton_l", "carton_w", "carton_h", "qty", "overhang"):
                return u.inv(tid, "bad_carton")
        cl = u.int_in(d["carton_l"], 1, 96)
        cw = u.int_in(d["carton_w"], 1, 96)
        ch = u.int_in(d["carton_h"], 1, 96)
        qty = u.int_in(d["qty"], 1, 100000)
        ov = u.int_in(d["overhang"], 0, 4)
        if None in (cl, cw, ch, qty, ov):
            return u.inv(tid, "bad_carton")
        uw, ud = 48 + 2 * ov, 40 + 2 * ov
        a = (uw // cl) * (ud // cw)
        b = (uw // cw) * (ud // cl)
        q1 = 2 * (uw // cl) + (uw // cw) * ((ud - 2 * cw) // cl) if ud >= 2 * cw else 0
        q2 = 2 * (ud // cl) + ((uw - 2 * cw) // cl) * (ud // cw) if uw >= 2 * cw else 0
        c = q1 if q1 > q2 else q2
        best = max(a, b, c)
        if best == 0:
            kind, per = "none", 0
        elif a == best:
            kind, per = "lengthwise", a
        elif b == best:
            kind, per = "crosswise", b
        else:
            kind, per = "pinwheel", c
        tiers = (qty + per - 1) // per if per else 0
        cap = per * tiers
        return {"task_id": tid, "status": "valid", "pallet_l": 48, "pallet_w": 40, "usable_l": uw,
                "usable_w": ud, "lengthwise": a, "crosswise": b, "pinwheel": c,
                "best_layout": kind, "per_layer": per, "tiers": tiers, "total_capacity": cap,
                "fits": per > 0 and cap >= qty}

    def fn_check_dim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_parcel")
        keys = ("l", "w", "h", "weight_oz", "divisor", "invoice_dim_oz", "invoice_ahs", "invoice_os")
        need = [k for k in keys if k not in d]
        if need:
            return u.need(tid, need)
        for k in d:
            if k not in keys:
                return u.inv(tid, "bad_parcel")
        l = u.int_in(d["l"], 1, 300)
        w = u.int_in(d["w"], 1, 300)
        h = u.int_in(d["h"], 1, 300)
        wt = u.int_in(d["weight_oz"], 1, 5000)
        dv = u.int_in(d["divisor"], 1, 500)
        idim = u.int_in(d["invoice_dim_oz"], 0, 5000)
        iahs = u.int_in(d["invoice_ahs"], 0, 1)
        ios = u.int_in(d["invoice_os"], 0, 1)
        if None in (l, w, h, wt, dv, idim, iahs, ios):
            return u.inv(tid, "bad_parcel")
        vol = l * w * h
        dim_oz = -(-vol // dv)
        billable = max(wt, dim_oz)
        mx = max(l, w, h)
        lg = mx + 2 * ((l + w + h) - mx)
        need_ahs = lg > 105 or mx > 48
        need_os = lg > 130 or mx > 96
        too_big = lg > 165 or mx > 108
        ua = iahs == 1 and not need_ahs
        uo = ios == 1 and not need_os
        dok = idim == dim_oz
        return {"task_id": tid, "status": "valid", "volume_in3": vol, "dim_oz": dim_oz,
                "billable_oz": billable, "length_girth_in": lg, "ahs_required": need_ahs,
                "oversize_required": need_os, "over_max": too_big, "dim_weight_ok": dok,
                "unauthorized_ahs": ua, "unauthorized_oversize": uo,
                "compliant": dok and not ua and not uo and not too_big}

    def fn_check_shop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "no_service")
        keys = ("l", "w", "h", "weight_oz", "zone", "sla_days")
        need = [k for k in keys if k not in d]
        if need:
            return u.need(tid, need)
        for k in d:
            if k not in keys:
                return u.inv(tid, "no_service")
        l = u.int_in(d["l"], 1, 200)
        w = u.int_in(d["w"], 1, 200)
        h = u.int_in(d["h"], 1, 200)
        wt = u.int_in(d["weight_oz"], 1, 5000)
        zone = u.int_in(d["zone"], 1, 9)
        sla = u.int_in(d["sla_days"], 1, 10)
        if None in (l, w, h, wt, zone, sla):
            return u.inv(tid, "no_service")
        vol = l * w * h
        mx = max(l, w, h)
        lg = mx + 2 * (l + w + h - mx)
        d139 = -(-vol // 139)
        d166 = -(-vol // 166)
        tier = -(-vol // 144)
        tier = max(1, min(6, tier))
        cubic = vol <= 864 and wt <= 1120 and zone <= 8
        cands = []
        if cubic:
            td = 1 + (zone - 1) // 2
            if td <= sla:
                cands.append((600 + 45 * zone + 25 * tier, 0, "usps_cubic", td))
        if wt <= 1120:
            td = 2 + (zone - 1) // 2
            if td <= sla:
                bw = max(wt, d166)
                cands.append((750 + 50 * zone + bw // 2, 1, "usps_ground_advantage", td))
        if wt <= 2400 and lg <= 165:
            bw = max(wt, d139)
            td = 2 + (zone + 1) // 2
            if td <= sla:
                cands.append((1000 + 70 * zone + bw // 2, 2, "ups_ground", td))
            td = 2 + zone // 2
            if td <= sla:
                cands.append((950 + 65 * zone + bw // 2, 3, "fedex_ground", td))
        win = min(cands) if cands else (0, 0, "none", 0)
        return {"task_id": tid, "status": "valid", "volume_in3": vol, "cubic_volume_ok": vol <= 864,
                "cubic_eligible": cubic, "dim_oz": d139, "billable_oz": max(wt, d139),
                "length_girth_in": lg, "eligible_options": len(cands), "best_service": win[2],
                "best_cents": win[0], "best_transit_days": win[3]}

    def fn_check_turn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_turn")
        keys = ("ssl", "term", "hos", "stops")
        need = [k for k in keys if k not in d]
        if need:
            return u.need(tid, need)
        for k in d:
            if k not in keys:
                return u.inv(tid, "bad_turn")
        ssl = u.str_id(d["ssl"], 16)
        term = u.str_id(d["term"], 16)
        hos = u.int_in(d["hos"], 1, 1000)
        rows = d["stops"]
        if ssl is None or term is None or hos is None or not isinstance(rows, list) or len(rows) < 1 or len(rows) > 6:
            return u.inv(tid, "bad_turn")
        valid = []
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_turn")
            for k in row:
                if k not in ("kind", "ssl", "term", "slot", "min"):
                    return u.inv(tid, "bad_turn")
            for k in ("kind", "ssl", "term", "slot", "min"):
                if k not in row:
                    return u.inv(tid, "bad_turn")
            kind = row["kind"]
            if not isinstance(kind, str) or (kind != "empty" and kind != "full"):
                return u.inv(tid, "bad_turn")
            s = u.str_id(row["ssl"], 16)
            t = u.str_id(row["term"], 16)
            slot = u.int_in(row["slot"], 1, 999)
            mn = u.int_in(row["min"], 1, 600)
            if s is None or t is None or slot is None or mn is None:
                return u.inv(tid, "bad_turn")
            valid.append((kind, s, t, slot, mn))
        es, fs = [], []
        for kind, s, t, slot, mn in valid:
            if s == ssl and t == term:
                if kind == "empty":
                    es.append((slot, mn))
                if kind == "full":
                    fs.append((slot, mn))
        pair_opts = []
        for a in es:
            for b in fs:
                if a[0] != b[0]:
                    pair_opts.append((a[0], b[0], a[1] + b[1]))
        pair_opts = sorted(set(pair_opts))
        state = [0, 0, []]

        def walk(start, slots, mins, picked):
            snap = sorted(picked)
            cnt = len(snap)
            if cnt > state[0] or (cnt == state[0] and (mins < state[1] or (mins == state[1] and snap < state[2]))):
                state[0], state[1], state[2] = cnt, mins, snap
            for j in range(start, len(pair_opts)):
                x, y, cost = pair_opts[j]
                if x in slots or y in slots or mins + cost > hos:
                    continue
                picked.append((x, y, cost))
                walk(j + 1, slots | {x, y}, mins + cost, picked)
                picked.pop()

        walk(0, set(), 0, [])
        out_pairs = [{"empty_slot": x, "full_slot": y, "minutes": c} for x, y, c in state[2]]
        return {"task_id": tid, "status": "valid", "matched_stops": state[0] * 2,
                "paired_turns": state[0], "pairs": out_pairs, "total_minutes": state[1],
                "hos_min": hos, "hos_ok": state[1] <= hos, "feasible": state[0] > 0}

    CHECK_FNS = {
        "mfg-pallet-rack-beam-load-qa": fn_check_rack,
        "mfg-pallet-tihi-overhang-opt": fn_check_tihi,
        "mfg-parcel-dim-oversize-audit": fn_check_dim,
        "mfg-parcel-multi-carrier-shop": fn_check_shop,
        "mfg-port-dual-turn-gate-opt": fn_check_turn,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
}


TITLE_TO_TASK: dict[str, str] = {
  "EDI X12 846 Inventory Inquiry/Advice to warehouse available-to-promise CSV": "mfg-edi-846-inventory-advice",
  "Retail EDI X12 852 Product Activity Data to store sell-through conservation": "mfg-edi-852-pos-activity-tie",
  "EDI X12 855 Ack vs original 850 PO to price, qty and ship-date delta JSON": "mfg-edi-855-po-ack-variance",
  "Raw EDI X12 856 ASN to HL hierarchy tree and SSCC-18 check-digit audit": "mfg-edi-856-asn-hl-tree-qa",
  "EDI X12 860 PO Change Request to line-level POC add/cancel/modify diff": "mfg-edi-860-po-change-delta",
  "Warehouse rack beam/upright ratings + pallet weights to bay overload audit": "mfg-pallet-rack-beam-load-qa",
  "Carton footprints + 48x40 GMA pallet to optimal rotated Ti-Hi pattern JSON": "mfg-pallet-tihi-overhang-opt",
  "Parcel manifest dims/weights vs invoice to DIM-divisor & AHS surcharge check": "mfg-parcel-dim-oversize-audit",
  "Daily outbound shipments to USPS Cubic, Ground Advantage, UPS & FedEx best rate": "mfg-parcel-multi-carrier-shop",
  "Port import pickups + empty returns to dual-transaction appointment schedule": "mfg-port-dual-turn-gate-opt"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Keep every [...] as a JSON array (even 1-element [x]), keep every quoted string as one JSON string verbatim (never unquote numeric strings or split on ; | =), and keep unquoted numbers/booleans exact."]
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
