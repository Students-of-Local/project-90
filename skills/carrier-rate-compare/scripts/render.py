#!/usr/bin/env python3
"""Deterministic renderer for carrier-rate-compare."""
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
  "carrier-rate-compare": "carrier-rate-compare",
  "dock-door-appointment-grid": "dock-door-appointment-grid",
  "mfg-3pl-storage-snapshot-bill": "mfg-3pl-storage-snapshot-bill",
  "mfg-dual-source-split-audit": "mfg-dual-source-split-audit",
  "mfg-dunnage-corrugated-burn": "mfg-dunnage-corrugated-burn",
  "mfg-forecast-wape-mape-bias": "mfg-forecast-wape-mape-bias",
  "mfg-kanban-loop-card-sizing": "mfg-kanban-loop-card-sizing",
  "mfg-kitting-workorder-genealogy": "mfg-kitting-workorder-genealogy",
  "mfg-mrp-net-req-explosion": "mfg-mrp-net-req-explosion",
  "mfg-order-cartonization-opt": "mfg-order-cartonization-opt"
}
REQ_FIELDS = {
  "carrier-rate-compare": [
    "sla_d",
    "quotes_csv"
  ],
  "dock-door-appointment-grid": [
    "buf_m",
    "doors",
    "trucks_csv"
  ],
  "mfg-3pl-storage-snapshot-bill": [
    "mode",
    "rate_c",
    "inv_c",
    "snaps_csv"
  ],
  "mfg-dual-source-split-audit": [
    "rules",
    "pos_csv"
  ],
  "mfg-dunnage-corrugated-burn": [
    "orders",
    "cartons",
    "stock",
    "lead_d",
    "win_d"
  ],
  "mfg-forecast-wape-mape-bias": [
    "rows"
  ],
  "mfg-kanban-loop-card-sizing": [
    "usage",
    "lt_days",
    "safety_bps",
    "bin_qty",
    "max_bins"
  ],
  "mfg-kitting-workorder-genealogy": [
    "wo",
    "kit_qty",
    "fin_lot",
    "bom",
    "lots"
  ],
  "mfg-mrp-net-req-explosion": [
    "sku",
    "oh",
    "ss",
    "lot",
    "lt",
    "gross",
    "po"
  ],
  "mfg-order-cartonization-opt": [
    "pad",
    "items",
    "boxes"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "carrier-rate-compare": [
    "quotes",
    "quotes_csv",
    "sla_d"
  ],
  "dock-door-appointment-grid": [
    "buf_m",
    "doors",
    "trucks",
    "trucks_csv"
  ],
  "mfg-3pl-storage-snapshot-bill": [
    "inv_c",
    "mode",
    "rate_c",
    "snaps",
    "snaps_csv"
  ],
  "mfg-dual-source-split-audit": [
    "pos",
    "pos_csv",
    "rules"
  ],
  "mfg-dunnage-corrugated-burn": [
    "cartons",
    "lead_d",
    "orders",
    "stock",
    "win_d"
  ],
  "mfg-forecast-wape-mape-bias": [
    "rows",
    "rows_csv"
  ],
  "mfg-kanban-loop-card-sizing": [
    "bin_qty",
    "lt_days",
    "max_bins",
    "min_bins",
    "safety_bps",
    "usage"
  ],
  "mfg-kitting-workorder-genealogy": [
    "bom",
    "fin_lot",
    "kit_qty",
    "lots",
    "wo"
  ],
  "mfg-mrp-net-req-explosion": [
    "gross",
    "lot",
    "lt",
    "oh",
    "po",
    "sku",
    "ss"
  ],
  "mfg-order-cartonization-opt": [
    "boxes",
    "dim_div",
    "items",
    "pad"
  ]
}.items()}
CSV_MODES = {
  "carrier-rate-compare": [
    "quotes",
    "quotes_csv"
  ],
  "dock-door-appointment-grid": [
    "trucks",
    "trucks_csv"
  ],
  "mfg-3pl-storage-snapshot-bill": [
    "snaps",
    "snaps_csv"
  ],
  "mfg-dual-source-split-audit": [
    "pos",
    "pos_csv"
  ],
  "mfg-forecast-wape-mape-bias": [
    "rows",
    "rows_csv"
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
    from collections import defaultdict

    from fractions import Fraction

    from typing import Any


    def fn_render_rate_cmp(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        sla_d = u.int_in(d["sla_d"], 1, 30)
        if sla_d is None:
            return u.inv(tid, "bad_row")
        parsed = []
        if "quotes_csv" in d:
            raw_rows = u.parse_csv(d["quotes_csv"], ("id", "d", "base_c", "fsc_bps", "res_c", "das_c"), 50)
            if raw_rows is None:
                return u.inv(tid, "bad_row")
            for r in raw_rows:
                cid = u.str_id(r[0], 32)
                td = u.csv_int(r[1], 1, 60)
                bc = u.csv_int(r[2], 0, 10000000)
                fb = u.csv_int(r[3], 0, 10000)
                rc = u.csv_int(r[4], 0, 1000000)
                dc = u.csv_int(r[5], 0, 1000000)
                if None in (cid, td, bc, fb, rc, dc):
                    return u.inv(tid, "bad_row")
                parsed.append((cid, td, bc, fb, rc, dc))
        else:
            arr = d["quotes"]
            if type(arr) is not list or not (1 <= len(arr) <= 50):
                return u.inv(tid, "bad_row")
            req_k = {"id", "d", "base_c", "fsc_bps", "res_c", "das_c"}
            for item in arr:
                if type(item) is not dict or set(item.keys()) != req_k:
                    return u.inv(tid, "bad_row")
                cid = u.str_id(item["id"], 32)
                td = u.int_in(item["d"], 1, 60)
                bc = u.int_in(item["base_c"], 0, 10000000)
                fb = u.int_in(item["fsc_bps"], 0, 10000)
                rc = u.int_in(item["res_c"], 0, 1000000)
                dc = u.int_in(item["das_c"], 0, 1000000)
                if None in (cid, td, bc, fb, rc, dc):
                    return u.inv(tid, "bad_row")
                parsed.append((cid, td, bc, fb, rc, dc))
        seen_ids = set()
        rows_out = []
        elig = []
        for cid, td, bc, fb, rc, dc in parsed:
            if cid in seen_ids:
                return u.inv(tid, "bad_row")
            seen_ids.add(cid)
            fsc_c = u.div_he(bc * fb, 10000)
            fee_c = rc + dc
            total_c = bc + fsc_c + fee_c
            ok = td <= sla_d
            rows_out.append({
                "id": cid, "d": td, "base_c": bc,
                "fsc_c": fsc_c, "fee_c": fee_c, "total_c": total_c, "ok": ok,
            })
            if ok:
                elig.append((total_c, td, cid))
        rows_out.sort(key=lambda x: x["id"])
        if elig:
            best_c, _bd, winner = min(elig)
        else:
            best_c, winner = None, None
        return {"task_id": tid, "status": "valid", "sla_d": sla_d, "winner": winner, "best_c": best_c, "rows": rows_out}

    def fn_render_dock_grid(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        buf_m = u.int_in(d["buf_m"], 0, 180)
        doors_raw = d["doors"]
        if buf_m is None or type(doors_raw) is not list or not (1 <= len(doors_raw) <= 30):
            return u.inv(tid, "bad_row")
        doors = []
        door_ids = set()
        for item in doors_raw:
            if type(item) is not dict or set(item.keys()) != {"id", "t"}:
                return u.inv(tid, "bad_row")
            did = u.str_id(item["id"], 32)
            dt = item["t"]
            if did is None or dt not in ("d", "r") or did in door_ids:
                return u.inv(tid, "bad_row")
            door_ids.add(did)
            doors.append((did, dt))
        trucks = []
        if "trucks_csv" in d:
            csv_rows = u.parse_csv(d["trucks_csv"], ("id", "t", "eta_m", "dur_m"), 50)
            if csv_rows is None:
                return u.inv(tid, "bad_row")
            for r in csv_rows:
                kid = u.str_id(r[0], 32)
                kt = r[1]
                eta = u.csv_int(r[2], 0, 1440)
                dur = u.csv_int(r[3], 1, 720)
                if kid is None or kt not in ("d", "r") or eta is None or dur is None:
                    return u.inv(tid, "bad_row")
                trucks.append((eta, dur, kid, kt))
        else:
            t_raw = d["trucks"]
            if type(t_raw) is not list or not (1 <= len(t_raw) <= 50):
                return u.inv(tid, "bad_row")
            for item in t_raw:
                if type(item) is not dict or set(item.keys()) != {"id", "t", "eta_m", "dur_m"}:
                    return u.inv(tid, "bad_row")
                kid = u.str_id(item["id"], 32)
                kt = item["t"]
                eta = u.int_in(item["eta_m"], 0, 1440)
                dur = u.int_in(item["dur_m"], 1, 720)
                if kid is None or kt not in ("d", "r") or eta is None or dur is None:
                    return u.inv(tid, "bad_row")
                trucks.append((eta, dur, kid, kt))
        seen_t = set()
        for _e, _du, kid, _kt in trucks:
            if kid in seen_t:
                return u.inv(tid, "bad_row")
            seen_t.add(kid)
        trucks.sort()
        ready = {did: 0 for did, _dt in doors}
        appts = []
        max_wait = 0
        for eta, dur, kid, kt in trucks:
            cands = []
            for did, dt in doors:
                if kt == "r" and dt != "r":
                    continue
                st = eta if eta >= ready[did] else ready[did]
                pref = 0 if dt == kt else 1
                cands.append((st, pref, did))
            if not cands:
                return u.inv(tid, "no_door")
            st, _pref, chosen = min(cands)
            end = st + dur
            ready[chosen] = end + buf_m
            wait = st - eta
            if wait > max_wait:
                max_wait = wait
            appts.append({"id": kid, "t": kt, "door": chosen, "start_m": st, "end_m": end, "wait_m": wait})
        return {"task_id": tid, "status": "valid", "buf_m": buf_m, "max_wait_m": max_wait, "appts": appts}

    def fn_render_tpl_bill(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        mode = d["mode"]
        rate_c = u.int_in(d["rate_c"], 0, 10000000)
        inv_c = u.int_in(d["inv_c"], 0, 10000000000)
        if mode not in ("peak", "avg", "anniv") or rate_c is None or inv_c is None:
            return u.inv(tid, "bad_row")
        snaps = []
        if "snaps_csv" in d:
            raw_rows = u.parse_csv(d["snaps_csv"], ("day", "pallets", "anniv"), 50)
            if raw_rows is None:
                return u.inv(tid, "bad_row")
            for r in raw_rows:
                dt = u.parse_date(r[0])
                pal = u.csv_int(r[1], 0, 1000000)
                ann = u.csv_bool(r[2])
                if None in (dt, pal, ann):
                    return u.inv(tid, "bad_row")
                snaps.append((dt, pal, ann))
        else:
            arr = d["snaps"]
            if type(arr) is not list or not (1 <= len(arr) <= 50):
                return u.inv(tid, "bad_row")
            for item in arr:
                if type(item) is not dict or set(item.keys()) != {"day", "pallets", "anniv"}:
                    return u.inv(tid, "bad_row")
                dt = u.parse_date(item["day"])
                pal = u.int_in(item["pallets"], 0, 1000000)
                ann = item["anniv"] if type(item["anniv"]) is bool else None
                if None in (dt, pal, ann):
                    return u.inv(tid, "bad_row")
                snaps.append((dt, pal, ann))
        seen_d = set()
        peak_p = 0
        sum_p = 0
        anniv_p = 0
        for dt, pal, ann in snaps:
            if dt in seen_d:
                return u.inv(tid, "bad_row")
            seen_d.add(dt)
            if pal > peak_p:
                peak_p = pal
            sum_p += pal
            if ann:
                anniv_p += pal
        days = len(snaps)
        peak_c = peak_p * rate_c
        avg_c = u.div_he(sum_p * rate_c, days)
        anniv_c = anniv_p * rate_c
        if mode == "peak":
            exp_c = peak_c
        elif mode == "avg":
            exp_c = avg_c
        else:
            exp_c = anniv_c
        var_c = inv_c - exp_c
        return {
            "task_id": tid, "status": "valid", "days": days, "peak_p": peak_p,
            "sum_p": sum_p, "anniv_p": anniv_p, "peak_c": peak_c, "avg_c": avg_c,
            "anniv_c": anniv_c, "exp_c": exp_c, "inv_c": inv_c, "var_c": var_c, "match": var_c == 0,
        }

    def fn_render_split_aud(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        rules_raw = d["rules"]
        if type(rules_raw) is not list or not (1 <= len(rules_raw) <= 20):
            return u.inv(tid, "bad_row")
        rules = {}
        for item in rules_raw:
            if type(item) is not dict or set(item.keys()) != {"cmd", "p_sup", "tgt_bps"}:
                return u.inv(tid, "bad_row")
            cmd = u.str_id(item["cmd"], 32)
            ps = u.str_id(item["p_sup"], 32)
            tgt = u.int_in(item["tgt_bps"], 0, 10000)
            if None in (cmd, ps, tgt) or cmd in rules:
                return u.inv(tid, "bad_row")
            rules[cmd] = (ps, tgt)
        pos = []
        if "pos_csv" in d:
            raw_rows = u.parse_csv(d["pos_csv"], ("cmd", "sup", "qty", "unit_c"), 50)
            if raw_rows is None:
                return u.inv(tid, "bad_row")
            for r in raw_rows:
                cmd = u.str_id(r[0], 32)
                sup = u.str_id(r[1], 32)
                qty = u.csv_int(r[2], 1, 1000000)
                uc = u.csv_int(r[3], 0, 10000000)
                if None in (cmd, sup, qty, uc) or cmd not in rules:
                    return u.inv(tid, "bad_row")
                pos.append((cmd, sup, qty, uc))
        else:
            arr = d["pos"]
            if type(arr) is not list or not (1 <= len(arr) <= 50):
                return u.inv(tid, "bad_row")
            for item in arr:
                if type(item) is not dict or set(item.keys()) != {"cmd", "sup", "qty", "unit_c"}:
                    return u.inv(tid, "bad_row")
                cmd = u.str_id(item["cmd"], 32)
                sup = u.str_id(item["sup"], 32)
                qty = u.int_in(item["qty"], 1, 1000000)
                uc = u.int_in(item["unit_c"], 0, 10000000)
                if None in (cmd, sup, qty, uc) or cmd not in rules:
                    return u.inv(tid, "bad_row")
                pos.append((cmd, sup, qty, uc))
        agg = {cmd: [0, 0, 0, 0] for cmd in rules}
        for cmd, sup, qty, uc in pos:
            ps, _tgt = rules[cmd]
            spend = qty * uc
            a = agg[cmd]
            a[1] += qty
            a[3] += spend
            if sup == ps:
                a[0] += qty
                a[2] += spend
        rows_out = []
        any_drift = False
        for cmd in sorted(rules):
            _ps, tgt = rules[cmd]
            pu, tu, pc, tc = agg[cmd]
            if tu == 0:
                return u.inv(tid, "bad_row")
            u_bps = u.div_he(pu * 10000, tu)
            u_dev = u_bps - tgt
            # Compare exact shares before rounding for display.
            u_dr = abs(pu * 10000 - tgt * tu) > 500 * tu
            if tc > 0:
                c_bps = u.div_he(pc * 10000, tc)
                c_dev = c_bps - tgt
                c_dr = abs(pc * 10000 - tgt * tc) > 500 * tc
            else:
                c_bps, c_dev, c_dr = None, None, False
            dr = u_dr or c_dr
            if dr:
                any_drift = True
            rows_out.append({
                "cmd": cmd, "tgt_bps": tgt, "p_qty": pu, "tot_qty": tu,
                "u_bps": u_bps, "u_dev_bps": u_dev, "u_drift": u_dr,
                "p_c": pc, "tot_c": tc, "c_bps": c_bps, "c_dev_bps": c_dev,
                "c_drift": c_dr, "drift": dr,
            })
        return {"task_id": tid, "status": "valid", "band_bps": 500, "any_drift": any_drift, "rows": rows_out}

    def fn_render_dun_burn(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        lead_d = u.int_in(d["lead_d"], 0, 365)
        win_d = u.int_in(d["win_d"], 1, 365)
        ord_raw = d["orders"]
        cat_raw = d["cartons"]
        stk = d["stock"]
        if lead_d is None or win_d is None:
            return u.inv(tid, "bad_row")
        if type(ord_raw) is not list or not (1 <= len(ord_raw) <= 50):
            return u.inv(tid, "bad_row")
        if type(cat_raw) is not list or not (1 <= len(cat_raw) <= 30):
            return u.inv(tid, "bad_row")
        if type(stk) is not dict or set(stk.keys()) != {"box", "tape", "void", "r_in"}:
            return u.inv(tid, "bad_row")
        s_tape = u.int_in(stk["tape"], 0, 100000)
        s_void = u.int_in(stk["void"], 0, 1000000)
        r_in = u.int_in(stk["r_in"], 1, 100000)
        s_box_raw = stk["box"]
        if None in (s_tape, s_void, r_in) or type(s_box_raw) is not dict or len(s_box_raw) > 30:
            return u.inv(tid, "bad_row")
        s_box = {}
        for bk, bv in s_box_raw.items():
            bid = u.str_id(bk, 32)
            bqty = u.int_in(bv, 0, 1000000)
            if bid is None or bqty is None:
                return u.inv(tid, "bad_row")
            s_box[bid] = bqty
        cmap = {}
        for item in cat_raw:
            if type(item) is not dict or set(item.keys()) != {"sku", "box", "cap", "t_in", "v_cf"}:
                return u.inv(tid, "bad_row")
            sku = u.str_id(item["sku"], 32)
            box = u.str_id(item["box"], 32)
            cap = u.int_in(item["cap"], 1, 10000)
            t_in = u.int_in(item["t_in"], 0, 10000)
            v_cf = u.int_in(item["v_cf"], 0, 1000)
            if None in (sku, box, cap, t_in, v_cf) or sku in cmap:
                return u.inv(tid, "bad_row")
            cmap[sku] = (box, cap, t_in, v_cf)
        sku_qty = {}
        for item in ord_raw:
            if type(item) is not dict or set(item.keys()) != {"sku", "qty"}:
                return u.inv(tid, "bad_row")
            sku = u.str_id(item["sku"], 32)
            qty = u.int_in(item["qty"], 1, 100000)
            if sku is None or qty is None or sku not in cmap:
                return u.inv(tid, "bad_row")
            sku_qty[sku] = sku_qty.get(sku, 0) + qty
        box_need = {}
        tape_in_need = 0
        void_need = 0
        for sku, qty in sku_qty.items():
            box, cap, t_in, v_cf = cmap[sku]
            n_box = (qty + cap - 1) // cap
            box_need[box] = box_need.get(box, 0) + n_box
            tape_in_need += n_box * t_in
            void_need += n_box * v_cf
        tape_need = 0 if tape_in_need == 0 else (tape_in_need + r_in - 1) // r_in
        lead_ti = 0 if tape_in_need == 0 else (tape_in_need * lead_d + win_d - 1) // win_d
        tape_lead = 0 if lead_ti == 0 else (lead_ti + r_in - 1) // r_in
        void_lead = 0 if void_need == 0 else (void_need * lead_d + win_d - 1) // win_d
        box_lead = {}
        box_ord = {}
        box_need_s = {}
        for bk in sorted(box_need):
            bn = box_need[bk]
            bl = 0 if bn == 0 else (bn * lead_d + win_d - 1) // win_d
            req = bn if bn >= bl else bl
            sh = req - s_box.get(bk, 0)
            box_need_s[bk] = bn
            box_lead[bk] = bl
            box_ord[bk] = sh if sh > 0 else 0
        t_req = tape_need if tape_need >= tape_lead else tape_lead
        v_req = void_need if void_need >= void_lead else void_lead
        tape_ord = t_req - s_tape if t_req > s_tape else 0
        void_ord = v_req - s_void if v_req > s_void else 0
        reorder = any(v > 0 for v in box_ord.values()) or tape_ord > 0 or void_ord > 0
        return {
            "task_id": tid, "status": "valid", "lead_d": lead_d, "win_d": win_d,
            "box_need": box_need_s, "box_lead": box_lead, "box_ord": box_ord,
            "tape_need": tape_need, "tape_lead": tape_lead, "tape_ord": tape_ord,
            "void_need": void_need, "void_lead": void_lead, "void_ord": void_ord,
            "reorder": reorder,
        }

    RENDER_FNS = {
        "carrier-rate-compare": fn_render_rate_cmp,
        "dock-door-appointment-grid": fn_render_dock_grid,
        "mfg-3pl-storage-snapshot-bill": fn_render_tpl_bill,
        "mfg-dual-source-split-audit": fn_render_split_aud,
        "mfg-dunnage-corrugated-burn": fn_render_dun_burn,
    }
    return RENDER_FNS


def _init_b1():
    from collections import Counter

    from fractions import Fraction

    import itertools

    import math

    from typing import Any


    def fn_render_forecast(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        obs: list[tuple[str, int, int, int]] = []
        if "rows_csv" in d:
            table = u.parse_csv(d["rows_csv"], ("sku", "p", "a", "f"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for cells in table:
                sku = u.str_id(cells[0], 40)
                p = u.csv_int(cells[1], 1, 1000)
                a = u.csv_int(cells[2], 0, 1000000)
                f = u.csv_int(cells[3], 0, 1000000)
                if sku is None or p is None or a is None or f is None:
                    return u.inv(tid, "bad_row")
                obs.append((sku, p, a, f))
        else:
            raw = d.get("rows")
            if type(raw) is not list or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_row")
            for item in raw:
                if type(item) is not dict or set(item.keys()) != {"sku", "p", "a", "f"}:
                    return u.inv(tid, "bad_row")
                sku = u.str_id(item["sku"], 40)
                p = u.int_in(item["p"], 1, 1000)
                a = u.int_in(item["a"], 0, 1000000)
                f = u.int_in(item["f"], 0, 1000000)
                if sku is None or p is None or a is None or f is None:
                    return u.inv(tid, "bad_row")
                obs.append((sku, p, a, f))

        by_sku: dict[str, list[tuple[int, int, int]]] = {}
        sum_a = 0
        sum_abs = 0
        sum_sig = 0
        zero_rows = 0
        zero_skus: set[str] = set()
        mape_sum = Fraction(0, 1)
        mape_cnt = 0

        for sku, p, a, f in obs:
            by_sku.setdefault(sku, []).append((p, a, f))
            err = f - a
            ae = -err if err < 0 else err
            sum_a += a
            sum_abs += ae
            sum_sig += err
            if a == 0:
                zero_rows += 1
                zero_skus.add(sku)
            else:
                mape_sum += Fraction(ae, a)
                mape_cnt += 1

        fva_n = 0
        c_act = 0
        c_f_err = 0
        c_n_err = 0
        for sku, seq in by_sku.items():
            seq.sort(key=lambda t: t[0])
            for i in range(len(seq)):
                if i > 0 and seq[i][0] == seq[i - 1][0]:
                    return u.inv(tid, "dup_period")
                if i > 0 and seq[i][0] == seq[i - 1][0] + 1:
                    pa = seq[i - 1][1]
                    ca, cf = seq[i][1], seq[i][2]
                    fe = cf - ca
                    ne = pa - ca
                    c_act += ca
                    c_f_err += -fe if fe < 0 else fe
                    c_n_err += -ne if ne < 0 else ne
                    fva_n += 1

        mad_x100 = u.div_he(sum_abs * 100, len(obs))
        wape_bps = u.div_he(sum_abs * 10000, sum_a) if sum_a > 0 else None
        bias_bps = u.div_he(sum_sig * 10000, sum_a) if sum_a > 0 else None
        mape_bps = u.div_he(mape_sum.numerator * 10000, mape_sum.denominator * mape_cnt) if mape_cnt > 0 else None

        if fva_n == 0 or c_act == 0:
            fva_wape_bps = None
            fva_verdict = "no_baseline"
            c_f_wape_bps = None
            c_n_wape_bps = None
        else:
            c_f_wape_bps = u.div_he(c_f_err * 10000, c_act)
            c_n_wape_bps = u.div_he(c_n_err * 10000, c_act)
            fva_wape_bps = u.div_he((c_n_err - c_f_err) * 10000, c_act)
            if c_f_err < c_n_err:
                fva_verdict = "added"
            elif c_f_err == c_n_err:
                fva_verdict = "neutral"
            else:
                fva_verdict = "destroyed"

        return {
            "task_id": tid,
            "status": "valid",
            "rows": len(obs),
            "zero_actual_rows": zero_rows,
            "zero_actual_skus": sorted(zero_skus),
            "sum_actual": sum_a,
            "sum_abs_err": sum_abs,
            "sum_signed_err": sum_sig,
            "mad_x100": mad_x100,
            "wape_bps": wape_bps,
            "mape_bps": mape_bps,
            "bias_bps": bias_bps,
            "fva_periods": fva_n,
            "fva_fc_wape_bps": c_f_wape_bps,
            "fva_naive_wape_bps": c_n_wape_bps,
            "fva_wape_bps": fva_wape_bps,
            "fva_verdict": fva_verdict,
        }

    def fn_render_kanban(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        usage = u.int_in(d.get("usage"), 1, 100000)
        lt_days = u.int_in(d.get("lt_days"), 1, 365)
        safety_bps = u.int_in(d.get("safety_bps"), 0, 10000)
        bin_qty = u.int_in(d.get("bin_qty"), 1, 100000)
        max_bins = u.int_in(d.get("max_bins"), 1, 100000)
        raw_min = d.get("min_bins")
        min_bins = 1 if raw_min is None else u.int_in(raw_min, 0, 100000)
        if None in (usage, lt_days, safety_bps, bin_qty, max_bins, min_bins):
            return u.inv(tid, "bad_num")
        if min_bins > max_bins:
            return u.inv(tid, "bad_shelf")

        num = usage * lt_days * (10000 + safety_bps)
        den = 10000 * bin_qty
        cards = (num + den - 1) // den
        req_qty = u.div_he(num, 10000)
        loop_qty = cards * bin_qty
        if cards < min_bins:
            shelf = "under"
        elif cards > max_bins:
            shelf = "over"
        else:
            shelf = "fit"

        return {
            "task_id": tid,
            "status": "valid",
            "cards": cards,
            "req_qty": req_qty,
            "loop_qty": loop_qty,
            "min_bins": min_bins,
            "max_bins": max_bins,
            "fits_shelf": min_bins <= cards <= max_bins,
            "shelf_status": shelf,
            "spare_bins": max_bins - cards,
            "gap_to_min": (min_bins - cards) if cards < min_bins else 0,
        }

    def fn_render_kitting(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        wo = u.str_id(d.get("wo"), 40)
        kit_qty = u.int_in(d.get("kit_qty"), 1, 10000)
        fin_lot = u.str_id(d.get("fin_lot"), 40)
        bom = d.get("bom")
        lots = d.get("lots")
        if wo is None or kit_qty is None or fin_lot is None:
            return u.inv(tid, "bad_hdr")
        if type(bom) is not list or not (1 <= len(bom) <= 30):
            return u.inv(tid, "bad_bom")
        if type(lots) is not list or not (1 <= len(lots) <= 50):
            return u.inv(tid, "bad_lots")

        req_map: dict[str, int] = {}
        for row in bom:
            if type(row) is not dict or set(row.keys()) != {"part", "per"}:
                return u.inv(tid, "bad_bom")
            part = u.str_id(row["part"], 40)
            per = u.int_in(row["per"], 1, 10000)
            if part is None or per is None:
                return u.inv(tid, "bad_bom")
            if part in req_map:
                return u.inv(tid, "dup_part")
            req_map[part] = kit_qty * per

        seen_lots: set[tuple[str, str]] = set()
        used_map: dict[str, int] = {p: 0 for p in req_map}
        lot_cnt: dict[str, int] = {p: 0 for p in req_map}
        trace: list[dict[str, Any]] = []
        for row in lots:
            if type(row) is not dict or set(row.keys()) != {"part", "lot", "qty"}:
                return u.inv(tid, "bad_lots")
            part = u.str_id(row["part"], 40)
            lot = u.str_id(row["lot"], 40)
            qty = u.int_in(row["qty"], 1, 1000000)
            if part is None or lot is None or qty is None:
                return u.inv(tid, "bad_lots")
            if part not in req_map:
                return u.inv(tid, "unknown_part")
            if lot == fin_lot:
                return u.inv(tid, "self_lot")
            if (part, lot) in seen_lots:
                return u.inv(tid, "dup_lot")
            seen_lots.add((part, lot))
            used_map[part] += qty
            lot_cnt[part] += 1
            trace.append({"parent": fin_lot, "part": part, "child": lot, "qty": qty})

        backflush: list[dict[str, Any]] = []
        total_qty = 0
        for part in sorted(req_map):
            if used_map[part] != req_map[part]:
                return u.inv(tid, "qty_mismatch")
            total_qty += used_map[part]
            backflush.append({"part": part, "req": req_map[part], "used": used_map[part], "lots": lot_cnt[part]})
        trace.sort(key=lambda e: (e["part"], e["child"]))

        return {
            "task_id": tid,
            "status": "valid",
            "wo": wo,
            "fin_lot": fin_lot,
            "kit_qty": kit_qty,
            "part_count": len(req_map),
            "lot_count": len(trace),
            "total_backflush": total_qty,
            "backflush": backflush,
            "genealogy": trace,
        }

    def fn_render_mrp(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        sku = u.str_id(d.get("sku"), 40)
        oh = u.int_in(d.get("oh"), 0, 1000000)
        ss = u.int_in(d.get("ss"), 0, 1000000)
        lot = u.int_in(d.get("lot"), 1, 1000000)
        lt = u.int_in(d.get("lt"), 0, 24)
        gross = d.get("gross")
        po = d.get("po")
        if sku is None or None in (oh, ss, lot, lt):
            return u.inv(tid, "bad_num")
        if type(gross) is not list or type(po) is not list or not (1 <= len(gross) <= 24):
            return u.inv(tid, "bad_list")
        if len(gross) != len(po):
            return u.inv(tid, "len_mismatch")
        gv: list[int] = []
        pv: list[int] = []
        for g, r in zip(gross, po):
            gi = u.int_in(g, 0, 1000000)
            ri = u.int_in(r, 0, 1000000)
            if gi is None or ri is None:
                return u.inv(tid, "bad_list")
            gv.append(gi)
            pv.append(ri)

        avail = oh
        periods: list[dict[str, Any]] = []
        in_rel: list[dict[str, Any]] = []
        past_rel: list[dict[str, Any]] = []
        sum_plan = 0
        for t in range(1, len(gv) + 1):
            g = gv[t - 1]
            r = pv[t - 1]
            pre = avail + r - g
            if pre < ss:
                net = ss - pre
                rcpt = ((net + lot - 1) // lot) * lot
                rel_p = t - lt
                rec = {"qty": rcpt, "due_p": t, "rel_p": rel_p, "past_due": rel_p < 1}
                if rel_p < 1:
                    past_rel.append(rec)
                else:
                    in_rel.append(rec)
            else:
                net = 0
                rcpt = 0
            end_oh = pre + rcpt
            sum_plan += rcpt
            periods.append({"p": t, "beg": avail, "po": r, "gross": g, "net": net, "rcpt": rcpt, "end": end_oh})
            avail = end_oh

        return {
            "task_id": tid,
            "status": "valid",
            "sku": sku,
            "ending_oh": avail,
            "total_gross": sum(gv),
            "total_po": sum(pv),
            "total_planned": sum_plan,
            "has_past_due": len(past_rel) > 0,
            "horizon_releases": in_rel,
            "past_due_releases": past_rel,
            "periods": periods,
        }

    def fn_render_carton(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        pad = u.int_in(d.get("pad"), 0, 20)
        raw_div = d.get("dim_div")
        dim_div = 5 if raw_div is None else u.int_in(raw_div, 1, 100)
        items = d.get("items")
        boxes = d.get("boxes")
        if pad is None or dim_div is None:
            return u.inv(tid, "bad_num")
        if type(items) is not list or not (1 <= len(items) <= 6):
            return u.inv(tid, "bad_item")
        if type(boxes) is not list or not (1 <= len(boxes) <= 10):
            return u.inv(tid, "bad_box")

        parsed_items: list[tuple[int, int, int, int]] = []
        for it in items:
            if type(it) is not dict or set(it.keys()) != {"l", "w", "h", "wt"}:
                return u.inv(tid, "bad_item")
            il = u.int_in(it["l"], 1, 200)
            iw = u.int_in(it["w"], 1, 200)
            ih = u.int_in(it["h"], 1, 200)
            iwt = u.int_in(it["wt"], 1, 50000)
            if None in (il, iw, ih, iwt):
                return u.inv(tid, "bad_item")
            parsed_items.append((il, iw, ih, iwt))

        cargo_wt = sum(x[3] for x in parsed_items)
        seen_ids: set[str] = set()
        cands: list[tuple[int, int, str, str, list[int], int, int]] = []

        for bx in boxes:
            if type(bx) is not dict:
                return u.inv(tid, "bad_box")
            ks = set(bx.keys())
            if not ({"id", "kind", "l", "w", "h", "tare"}.issubset(ks) and ks.issubset({"id", "kind", "l", "w", "h", "tare", "max_wt"})):
                return u.inv(tid, "bad_box")
            bid = u.str_id(bx["id"], 40)
            kind = bx["kind"]
            bl = u.int_in(bx["l"], 1, 300)
            bw = u.int_in(bx["w"], 1, 300)
            bh = u.int_in(bx["h"], 1, 300)
            tare = u.int_in(bx["tare"], 0, 10000)
            raw_mw = bx.get("max_wt")
            max_wt = 50000 if raw_mw is None else u.int_in(raw_mw, 1, 100000)
            if bid is None or kind not in ("mailer", "corrugated") or None in (bl, bw, bh, tare, max_wt):
                return u.inv(tid, "bad_box")
            if bid in seen_ids:
                return u.inv(tid, "dup_box")
            seen_ids.add(bid)

            cl, cw, ch = bl - 2 * pad, bw - 2 * pad, bh - 2 * pad
            if cl <= 0 or cw <= 0 or ch <= 0:
                continue
            actual_g = cargo_wt + tare
            if actual_g > max_wt:
                continue

            fits = False
            for ax, ay, az in ((cl, cw, ch), (cl, ch, cw), (cw, ch, cl)):
                lo_a, hi_a = (ax, ay) if ax <= ay else (ay, ax)
                h_sum = 0
                ok = True
                for il, iw, ih, _ in parsed_items:
                    best_z = -1
                    for ox, oy, oz in (
                        (il, iw, ih), (il, ih, iw), (iw, il, ih),
                        (iw, ih, il), (ih, il, iw), (ih, iw, il),
                    ):
                        lo_i, hi_i = (ox, oy) if ox <= oy else (oy, ox)
                        if lo_i <= lo_a and hi_i <= hi_a:
                            if best_z < 0 or oz < best_z:
                                best_z = oz
                    if best_z < 0:
                        ok = False
                        break
                    h_sum += best_z
                if ok and h_sum <= az:
                    fits = True
                    break
            if not fits:
                continue
            vol = bl * bw * bh
            dim_g = (vol + dim_div - 1) // dim_div
            charge_g = dim_g if dim_g > actual_g else actual_g
            cands.append((charge_g, vol, bid, kind, [cl, cw, ch], actual_g, dim_g))

        if not cands:
            return u.inv(tid, "no_box_fit")
        cands.sort(key=lambda c: (c[0], c[1], c[2]))
        charge_g, vol, bid, kind, eff, actual_g, dim_g = cands[0]

        return {
            "task_id": tid,
            "status": "valid",
            "model": "axis_aligned_stack_6rot_v1",
            "box_id": bid,
            "kind": kind,
            "pad_cm": pad,
            "dim_div": dim_div,
            "inner_eff": eff,
            "outer_vol": vol,
            "actual_g": actual_g,
            "dim_g": dim_g,
            "charge_g": charge_g,
            "bill_basis": "dim" if dim_g > actual_g else "actual",
        }

    RENDER_FNS = {
        "mfg-forecast-wape-mape-bias": fn_render_forecast,
        "mfg-kanban-loop-card-sizing": fn_render_kanban,
        "mfg-kitting-workorder-genealogy": fn_render_kitting,
        "mfg-mrp-net-req-explosion": fn_render_mrp,
        "mfg-order-cartonization-opt": fn_render_carton,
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
