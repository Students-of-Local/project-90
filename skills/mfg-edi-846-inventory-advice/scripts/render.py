#!/usr/bin/env python3
"""Deterministic renderer for mfg-edi-846-inventory-advice."""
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

    def render_846(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        csv_raw = d.get("items_csv")
        items = d.get("items")
        if csv_raw is None and items is None:
            return u.need(tid, ["items"])
        recs = []
        if csv_raw is not None:
            if not isinstance(csv_raw, str):
                return u.inv(tid, "bad_type")
            rows = u.parse_csv(csv_raw, ("f", "s", "q", "n"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            if len(rows) > 0 and list(rows[0]) == ["f", "s", "q", "n"]:
                rows = rows[1:]
            if len(rows) > 50:
                return u.inv(tid, "too_many_rows")
            for c in rows:
                if not isinstance(c, list) or len(c) != 4:
                    return u.inv(tid, "bad_csv")
                f = u.str_id(c[0], 80)
                s = u.str_id(c[1], 80)
                q = c[2] if isinstance(c[2], str) else ""
                n = u.csv_int(c[3], -1000000, 1000000)
                if f is None or s is None or n is None or q not in ("33", "99", "38"):
                    return u.inv(tid, "bad_row")
                recs.append((f, s, q, n))
        else:
            if not isinstance(items, list):
                return u.inv(tid, "bad_type")
            if len(items) > 50:
                return u.inv(tid, "too_many_rows")
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                f = u.str_id(it.get("f"), 80)
                s = u.str_id(it.get("s"), 80)
                q = it.get("q")
                n = u.int_in(it.get("n"), -1000000, 1000000)
                if f is None or s is None or n is None or q not in ("33", "99", "38"):
                    return u.inv(tid, "bad_row")
                recs.append((f, s, q, n))
        if len(recs) == 0:
            return u.inv(tid, "empty_rows")
        lab = {"33": "atp", "99": "on_hand", "38": "committed"}
        rows_out = []
        cnt = {}
        neg = []
        seen_neg = set()
        for f, s, q, n in recs:
            rows_out.append({"facility": f, "sku": s, "qty_type": lab[q], "qty": n})
            k = f + "/" + s
            cnt[k] = cnt.get(k, 0) + 1
            if q == "33" and n < 0 and k not in seen_neg:
                seen_neg.add(k)
                neg.append(k)
        rows_out.sort(key=lambda r: (r["facility"], r["sku"], r["qty_type"], r["qty"]))
        dups = sorted([k for k, v in cnt.items() if v > 1])
        neg.sort()
        return {"task_id": tid, "status": "valid", "count": len(rows_out), "rows": rows_out, "duplicates": dups, "negative_atp": neg}

    def render_852(tid, d, u):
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
        bad = []
        for it in recs:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_record")
            loc = u.str_id(it.get("loc"), 80)
            sku = u.str_id(it.get("sku"), 80)
            b = u.int_in(it.get("b"), -100000000, 100000000)
            r = u.int_in(it.get("r"), -100000000, 100000000)
            x = u.int_in(it.get("x"), -100000000, 100000000)
            t = u.int_in(it.get("t"), -100000000, 100000000)
            e = u.int_in(it.get("e"), -100000000, 100000000)
            if loc is None or sku is None or b is None or r is None or x is None or t is None or e is None:
                return u.inv(tid, "bad_record")
            exp = b + r - x - t
            if exp != e:
                bad.append({"location": loc, "sku": sku, "expected": exp, "ending": e})
        bad.sort(key=lambda m: (m["location"], m["sku"], m["expected"], m["ending"]))
        return {"task_id": tid, "status": "valid", "checked": len(recs), "balanced": len(bad) == 0, "mismatches": bad}

    def render_855(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("po", "ack", "se") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        po_raw = d.get("po")
        ack_raw = d.get("ack")
        if not isinstance(po_raw, list) or not isinstance(ack_raw, list):
            return u.inv(tid, "bad_type")
        se = u.int_in(d.get("se"), 0, 100000)
        if se is None:
            return u.inv(tid, "bad_se")
        if se != len(ack_raw):
            return u.inv(tid, "se_mismatch")
        if len(po_raw) == 0:
            return u.inv(tid, "empty_po")
        if len(po_raw) > 200 or len(ack_raw) > 200:
            return u.inv(tid, "too_many")
        pmap = {}
        for it in po_raw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_row")
            ln = u.int_in(it.get("ln"), 1, 1000000)
            q = u.int_in(it.get("q"), 0, 100000000)
            p = u.int_in(it.get("p"), 0, 100000000)
            if ln is None or q is None or p is None:
                return u.inv(tid, "bad_row")
            if ln in pmap:
                return u.inv(tid, "dup_line")
            pmap[ln] = (q, p)
        amap = {}
        for it in ack_raw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_row")
            ln = u.int_in(it.get("ln"), 1, 1000000)
            q = u.int_in(it.get("q"), 0, 100000000)
            p = u.int_in(it.get("p"), 0, 100000000)
            if ln is None or q is None or p is None:
                return u.inv(tid, "bad_row")
            if ln in amap:
                return u.inv(tid, "dup_line")
            bd_raw = it.get("bd")
            bd = None
            if bd_raw is not None and bd_raw != "":
                dt = u.parse_date(bd_raw)
                if dt is None:
                    return u.inv(tid, "bad_date")
                bd = dt.isoformat()
            amap[ln] = (q, p, bd)
        common = sorted([k for k in pmap if k in amap])
        cuts = []
        pvars = []
        for ln in common:
            pq, pp = pmap[ln]
            aq, ap, _ = amap[ln]
            if aq < pq:
                cuts.append({"line": ln, "po_qty": pq, "ack_qty": aq, "cut": pq - aq})
            if ap != pp:
                pvars.append({"line": ln, "po_price_cents": pp, "ack_price_cents": ap, "delta_cents": ap - pp})
        bos = []
        for ln in sorted(amap.keys()):
            if amap[ln][2] is not None:
                bos.append({"line": ln, "date": amap[ln][2]})
        miss_ln = sorted([k for k in pmap if k not in amap])
        extra_ln = sorted([k for k in amap if k not in pmap])
        tpq = sum(v[0] for v in pmap.values())
        taq = sum(v[0] for v in amap.values())
        tpc = sum(v[0] * v[1] for v in pmap.values())
        tac = sum(v[0] * v[1] for v in amap.values())
        return {"task_id": tid, "status": "valid", "se": se, "line_count": len(ack_raw), "qty_cuts": cuts, "backorders": bos, "price_variances": pvars, "missing_lines": miss_ln, "extra_lines": extra_ln, "total_po_qty": tpq, "total_ack_qty": taq, "total_po_cents": tpc, "total_ack_cents": tac}

    def render_856(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("nodes", "packs", "po") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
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
        info = {}
        for it in nodes:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_node")
            nid = u.int_in(it.get("id"), 1, 1000000)
            par = u.int_in(it.get("par"), 0, 1000000)
            lv = it.get("lv")
            if nid is None or par is None or lv not in ("S", "O", "T", "I", "P"):
                return u.inv(tid, "bad_node")
            if nid in info:
                return u.inv(tid, "dup_node")
            info[nid] = (par, lv)
        roots = [nid for nid, v in info.items() if v[0] == 0]
        if len(roots) != 1 or info[roots[0]][1] != "S":
            return u.inv(tid, "bad_root")
        for nid, v in info.items():
            if v[0] != 0 and v[0] not in info:
                return u.inv(tid, "bad_parent")
        for start in info:
            seen = set()
            cur = start
            while cur != 0:
                if cur in seen:
                    return u.inv(tid, "cycle")
                seen.add(cur)
                cur = info[cur][0]
        packed = 0
        bad_sscc = []
        for pk in packs:
            if not isinstance(pk, dict):
                return u.inv(tid, "bad_pack")
            par = u.int_in(pk.get("par"), 1, 1000000)
            q = u.int_in(pk.get("q"), 0, 1000000000)
            if par is None or q is None or par not in info:
                return u.inv(tid, "bad_pack")
            ss = pk.get("sscc")
            if not isinstance(ss, str) or len(ss) != 18:
                return u.inv(tid, "bad_sscc")
            for ch in ss:
                if ch not in "0123456789":
                    return u.inv(tid, "bad_sscc")
            packed += q
            tot = 0
            for idx in range(17):
                w = 3 if idx % 2 == 0 else 1
                tot += (ord(ss[16 - idx]) - 48) * w
            calc = (10 - (tot % 10)) % 10
            if calc != (ord(ss[17]) - 48):
                bad_sscc.append(ss)
        bad_sscc.sort()
        return {"task_id": tid, "status": "valid", "node_count": len(nodes), "root_id": roots[0], "pack_count": len(packs), "po_qty": po, "packed_qty": packed, "qty_ok": packed == po, "bad_sscc": bad_sscc, "sscc_ok": len(bad_sscc) == 0}

    def render_860(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("base", "chg", "tot") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        base_raw = d.get("base")
        chg_raw = d.get("chg")
        if not isinstance(base_raw, list) or not isinstance(chg_raw, list):
            return u.inv(tid, "bad_type")
        tot_exp = u.int_in(d.get("tot"), 0, 1000000000000000000)
        if tot_exp is None:
            return u.inv(tid, "bad_type")
        if len(base_raw) == 0:
            return u.inv(tid, "empty_base")
        if len(base_raw) > 100 or len(chg_raw) > 100:
            return u.inv(tid, "too_many")
        omap = {}
        for it in base_raw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_row")
            ln = u.int_in(it.get("ln"), 1, 1000000)
            q = u.int_in(it.get("q"), 0, 1000000000)
            p = u.int_in(it.get("p"), 0, 1000000000)
            if ln is None or q is None or p is None:
                return u.inv(tid, "bad_row")
            if ln in omap:
                return u.inv(tid, "dup_line")
            omap[ln] = (q, p)
        added = []
        cancelled = []
        for it in chg_raw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_change")
            ln = u.int_in(it.get("ln"), 1, 1000000)
            code = it.get("c")
            if ln is None or code not in ("AI", "CA", "QD", "PC"):
                return u.inv(tid, "bad_change")
            if code == "AI":
                if ln in omap:
                    return u.inv(tid, "line_exists")
                q = u.int_in(it.get("q"), 0, 1000000000)
                p = u.int_in(it.get("p"), 0, 1000000000)
                if q is None or p is None:
                    return u.inv(tid, "bad_change")
                omap[ln] = (q, p)
                added.append(ln)
            elif code == "CA":
                if ln not in omap:
                    return u.inv(tid, "missing_line")
                del omap[ln]
                cancelled.append(ln)
            elif code == "QD":
                if ln not in omap:
                    return u.inv(tid, "missing_line")
                q = u.int_in(it.get("q"), 0, 1000000000)
                if q is None:
                    return u.inv(tid, "bad_change")
                oldq, oldp = omap[ln]
                if q > oldq:
                    return u.inv(tid, "not_decrease")
                omap[ln] = (q, oldp)
            else:
                if ln not in omap:
                    return u.inv(tid, "missing_line")
                p = u.int_in(it.get("p"), 0, 1000000000)
                if p is None:
                    return u.inv(tid, "bad_change")
                oldq, oldp = omap[ln]
                omap[ln] = (oldq, p)
        lines = []
        total = 0
        for ln in sorted(omap.keys()):
            q, p = omap[ln]
            ext = q * p
            total += ext
            lines.append({"line": ln, "qty": q, "price_cents": p, "ext_cents": ext})
        return {"task_id": tid, "status": "valid", "lines": lines, "added": sorted(added), "cancelled": sorted(cancelled), "total_cents": total, "expected_total_cents": tot_exp, "total_ok": total == tot_exp}

    RENDER_FNS = {
        "mfg-edi-846-inventory-advice": render_846,
        "mfg-edi-852-pos-activity-tie": render_852,
        "mfg-edi-855-po-ack-variance": render_855,
        "mfg-edi-856-asn-hl-tree-qa": render_856,
        "mfg-edi-860-po-change-delta": render_860,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_rack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_rack")
        req = ("beams", "upright_cap")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_rack")
        cap = u.int_in(d["upright_cap"], 1, 500000)
        raw = d["beams"]
        if cap is None or not isinstance(raw, list) or not (1 <= len(raw) <= 16):
            return u.inv(tid, "bad_rack")
        beams = []
        for x in raw:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_rack")
            if any(k not in ("col", "left", "right", "cap") for k in x):
                return u.inv(tid, "bad_rack")
            if any(k not in x for k in ("col", "left", "right", "cap")):
                return u.inv(tid, "bad_rack")
            c = u.int_in(x["col"], 1, 50)
            l = u.int_in(x["left"], 0, 50000)
            r = u.int_in(x["right"], 0, 50000)
            p = u.int_in(x["cap"], 1, 200000)
            if c is None or l is None or r is None or p is None:
                return u.inv(tid, "bad_rack")
            beams.append((c, l, r, p))
        loads = {}
        over_bays = []
        pair_ok = True
        for i, (c, l, r, p) in enumerate(beams):
            if l + r > p:
                pair_ok = False
                over_bays.append(i + 1)
            loads[c] = loads.get(c, 0) + l + r
        over_cols = sorted(c for c in loads if loads[c] > cap)
        max_load = max(loads.values()) if loads else 0
        col_ok = not over_cols
        return {"task_id": tid, "status": "valid", "bay_count": len(beams), "pair_ok": pair_ok,
                "column_ok": col_ok, "overloaded_bays": over_bays, "overloaded_columns": over_cols,
                "max_column_load": max_load, "compliant": pair_ok and col_ok}

    def fn_render_tihi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_carton")
        req = ("carton_l", "carton_w", "carton_h", "qty", "overhang")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_carton")
        v = {}
        for k, lo, hi in (("carton_l", 1, 96), ("carton_w", 1, 96), ("carton_h", 1, 96),
                          ("qty", 1, 100000), ("overhang", 0, 4)):
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_carton")
            v[k] = x
        l, w, qty, ov = v["carton_l"], v["carton_w"], v["qty"], v["overhang"]
        W, D = 48 + 2 * ov, 40 + 2 * ov
        n_l = (W // l) * (D // w)
        n_r = (W // w) * (D // l)
        p1 = 2 * (W // l) + (W // w) * ((D - 2 * w) // l) if D >= 2 * w else 0
        p2 = 2 * (D // l) + ((W - 2 * w) // l) * (D // w) if W >= 2 * w else 0
        n_p = p1 if p1 > p2 else p2
        if max(n_l, n_r, n_p) == 0:
            layout, per = "none", 0
        elif n_l >= n_r and n_l >= n_p:
            layout, per = "lengthwise", n_l
        elif n_r >= n_p:
            layout, per = "crosswise", n_r
        else:
            layout, per = "pinwheel", n_p
        tiers = (qty + per - 1) // per if per > 0 else 0
        total = per * tiers
        return {"task_id": tid, "status": "valid", "pallet_l": 48, "pallet_w": 40, "usable_l": W,
                "usable_w": D, "lengthwise": n_l, "crosswise": n_r, "pinwheel": n_p,
                "best_layout": layout, "per_layer": per, "tiers": tiers, "total_capacity": total,
                "fits": per > 0 and total >= qty}

    def fn_render_dim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_parcel")
        req = ("l", "w", "h", "weight_oz", "divisor", "invoice_dim_oz", "invoice_ahs", "invoice_os")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_parcel")
        v = {}
        for k, lo, hi in (("l", 1, 300), ("w", 1, 300), ("h", 1, 300), ("weight_oz", 1, 5000),
                          ("divisor", 1, 500), ("invoice_dim_oz", 0, 5000),
                          ("invoice_ahs", 0, 1), ("invoice_os", 0, 1)):
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_parcel")
            v[k] = x
        l, w, h, wt, dv = v["l"], v["w"], v["h"], v["weight_oz"], v["divisor"]
        vol = l * w * h
        dim_oz = (vol + dv - 1) // dv
        billable = wt if wt > dim_oz else dim_oz
        mx = max(l, w, h)
        lg = mx + 2 * (l + w + h - mx)
        ahs_req = lg > 105 or mx > 48
        os_req = lg > 130 or mx > 96
        over_max = lg > 165 or mx > 108
        unauth_ahs = v["invoice_ahs"] == 1 and not ahs_req
        unauth_os = v["invoice_os"] == 1 and not os_req
        dim_ok = v["invoice_dim_oz"] == dim_oz
        compliant = dim_ok and not unauth_ahs and not unauth_os and not over_max
        return {"task_id": tid, "status": "valid", "volume_in3": vol, "dim_oz": dim_oz,
                "billable_oz": billable, "length_girth_in": lg, "ahs_required": ahs_req,
                "oversize_required": os_req, "over_max": over_max, "dim_weight_ok": dim_ok,
                "unauthorized_ahs": unauth_ahs, "unauthorized_oversize": unauth_os,
                "compliant": compliant}

    def fn_render_shop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "no_service")
        req = ("l", "w", "h", "weight_oz", "zone", "sla_days")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "no_service")
        v = {}
        for k, lo, hi in (("l", 1, 200), ("w", 1, 200), ("h", 1, 200), ("weight_oz", 1, 5000),
                          ("zone", 1, 9), ("sla_days", 1, 10)):
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "no_service")
            v[k] = x
        l, w, h, wt, zone, sla = v["l"], v["w"], v["h"], v["weight_oz"], v["zone"], v["sla_days"]
        vol = l * w * h
        mx = max(l, w, h)
        lg = mx + 2 * (l + w + h - mx)
        dim139 = (vol + 138) // 139
        dim166 = (vol + 165) // 166
        tier = (vol + 143) // 144
        if tier < 1:
            tier = 1
        if tier > 6:
            tier = 6
        cubic_ok = vol <= 864 and wt <= 1120 and zone <= 8
        opts = []
        if cubic_ok:
            days = 1 + (zone - 1) // 2
            if days <= sla:
                opts.append((600 + 45 * zone + 25 * tier, 0, "usps_cubic", days))
        if wt <= 1120:
            days = 2 + (zone - 1) // 2
            if days <= sla:
                bw = wt if wt > dim166 else dim166
                opts.append((750 + 50 * zone + bw // 2, 1, "usps_ground_advantage", days))
        if wt <= 2400 and lg <= 165:
            bw = wt if wt > dim139 else dim139
            d1 = 2 + (zone + 1) // 2
            if d1 <= sla:
                opts.append((1000 + 70 * zone + bw // 2, 2, "ups_ground", d1))
            d2 = 2 + zone // 2
            if d2 <= sla:
                opts.append((950 + 65 * zone + bw // 2, 3, "fedex_ground", d2))
        best = min(opts) if opts else (0, 0, "none", 0)
        return {"task_id": tid, "status": "valid", "volume_in3": vol, "cubic_volume_ok": vol <= 864,
                "cubic_eligible": cubic_ok, "dim_oz": dim139, "billable_oz": max(wt, dim139),
                "length_girth_in": lg, "eligible_options": len(opts), "best_service": best[2],
                "best_cents": best[0], "best_transit_days": best[3]}

    def fn_render_turn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_turn")
        req = ("ssl", "term", "hos", "stops")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_turn")
        ssl = u.str_id(d["ssl"], 16)
        term = u.str_id(d["term"], 16)
        hos = u.int_in(d["hos"], 1, 1000)
        raw = d["stops"]
        if ssl is None or term is None or hos is None or not isinstance(raw, list) or not (1 <= len(raw) <= 6):
            return u.inv(tid, "bad_turn")
        stops = []
        for x in raw:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_turn")
            if any(k not in ("kind", "ssl", "term", "slot", "min") for k in x):
                return u.inv(tid, "bad_turn")
            if any(k not in x for k in ("kind", "ssl", "term", "slot", "min")):
                return u.inv(tid, "bad_turn")
            kind = x["kind"]
            if not isinstance(kind, str) or kind not in ("empty", "full"):
                return u.inv(tid, "bad_turn")
            s = u.str_id(x["ssl"], 16)
            t = u.str_id(x["term"], 16)
            slot = u.int_in(x["slot"], 1, 999)
            mn = u.int_in(x["min"], 1, 600)
            if s is None or t is None or slot is None or mn is None:
                return u.inv(tid, "bad_turn")
            stops.append((kind, s, t, slot, mn))
        empties, fulls = [], []
        for kind, s, t, slot, mn in stops:
            if s == ssl and t == term:
                if kind == "empty":
                    empties.append((slot, mn))
                else:
                    fulls.append((slot, mn))
        cands = sorted(set((e[0], f[0], e[1] + f[1]) for e in empties for f in fulls if e[0] != f[0]))
        best_count, best_total, best_pairs = 0, 0, []

        def dfs(pos, used, total, chosen):
            nonlocal best_count, best_total, best_pairs
            snap = sorted(chosen)
            n = len(snap)
            if n > best_count or (n == best_count and (total < best_total or (total == best_total and snap < best_pairs))):
                best_count, best_total, best_pairs = n, total, snap
            for i in range(pos, len(cands)):
                a, b, mn = cands[i]
                if a in used or b in used or total + mn > hos:
                    continue
                chosen.append((a, b, mn))
                dfs(i + 1, used | {a, b}, total + mn, chosen)
                chosen.pop()

        dfs(0, set(), 0, [])
        pairs = [{"empty_slot": a, "full_slot": b, "minutes": mn} for a, b, mn in best_pairs]
        return {"task_id": tid, "status": "valid", "matched_stops": best_count * 2,
                "paired_turns": best_count, "pairs": pairs, "total_minutes": best_total,
                "hos_min": hos, "hos_ok": best_total <= hos, "feasible": best_count > 0}

    RENDER_FNS = {
        "mfg-pallet-rack-beam-load-qa": fn_render_rack,
        "mfg-pallet-tihi-overhang-opt": fn_render_tihi,
        "mfg-parcel-dim-oversize-audit": fn_render_dim,
        "mfg-parcel-multi-carrier-shop": fn_render_shop,
        "mfg-port-dual-turn-gate-opt": fn_render_turn,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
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
