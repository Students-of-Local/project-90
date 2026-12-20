#!/usr/bin/env python3
"""Clean-room independent verifier for carrier-rate-compare."""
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


    def fn_check_rate_cmp(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        sla_limit = u.int_in(d["sla_d"], 1, 30)
        if sla_limit is None:
            return u.inv(tid, "bad_row")
        if "quotes_csv" in d:
            grid = u.parse_csv(d["quotes_csv"], ("id", "d", "base_c", "fsc_bps", "res_c", "das_c"), 50)
            if grid is None:
                return u.inv(tid, "bad_row")
            src = []
            for row in grid:
                src.append({
                    "id": u.str_id(row[0], 32),
                    "d": u.csv_int(row[1], 1, 60),
                    "base_c": u.csv_int(row[2], 0, 10000000),
                    "fsc_bps": u.csv_int(row[3], 0, 10000),
                    "res_c": u.csv_int(row[4], 0, 1000000),
                    "das_c": u.csv_int(row[5], 0, 1000000),
                })
        else:
            raw_list = d["quotes"]
            if type(raw_list) is not list or len(raw_list) < 1 or len(raw_list) > 50:
                return u.inv(tid, "bad_row")
            fields = ("id", "d", "base_c", "fsc_bps", "res_c", "das_c")
            src = []
            for rec in raw_list:
                if type(rec) is not dict or len(rec) != 6 or any(f not in rec for f in fields):
                    return u.inv(tid, "bad_row")
                src.append({
                    "id": u.str_id(rec["id"], 32),
                    "d": u.int_in(rec["d"], 1, 60),
                    "base_c": u.int_in(rec["base_c"], 0, 10000000),
                    "fsc_bps": u.int_in(rec["fsc_bps"], 0, 10000),
                    "res_c": u.int_in(rec["res_c"], 0, 1000000),
                    "das_c": u.int_in(rec["das_c"], 0, 1000000),
                })
        ledger = {}
        champ_key = None
        for entry in src:
            if any(val is None for val in entry.values()):
                return u.inv(tid, "bad_row")
            key = entry["id"]
            if key in ledger:
                return u.inv(tid, "bad_row")
            q_val, rem = divmod(entry["base_c"] * entry["fsc_bps"], 10000)
            if rem * 2 > 10000 or (rem * 2 == 10000 and (q_val % 2 == 1)):
                q_val += 1
            acc = entry["res_c"] + entry["das_c"]
            tot = entry["base_c"] + q_val + acc
            is_ok = entry["d"] <= sla_limit
            ledger[key] = {
                "id": key, "d": entry["d"], "base_c": entry["base_c"],
                "fsc_c": q_val, "fee_c": acc, "total_c": tot, "ok": is_ok,
            }
            if is_ok:
                cand = (tot, entry["d"], key)
                if champ_key is None or cand < champ_key:
                    champ_key = cand
        ordered = [ledger[k] for k in sorted(ledger)]
        win_id = None if champ_key is None else champ_key[2]
        win_cost = None if champ_key is None else champ_key[0]
        return {"task_id": tid, "status": "valid", "sla_d": sla_limit, "winner": win_id, "best_c": win_cost, "rows": ordered}

    def fn_check_dock_grid(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        turn_buf = u.int_in(d["buf_m"], 0, 180)
        if turn_buf is None or type(d["doors"]) is not list:
            return u.inv(tid, "bad_row")
        if len(d["doors"]) == 0 or len(d["doors"]) > 30:
            return u.inv(tid, "bad_row")
        door_kind = {}
        for dr in d["doors"]:
            if type(dr) is not dict or len(dr) != 2 or "id" not in dr or "t" not in dr:
                return u.inv(tid, "bad_row")
            name = u.str_id(dr["id"], 32)
            kind = dr["t"]
            if name is None or kind not in ("d", "r") or name in door_kind:
                return u.inv(tid, "bad_row")
            door_kind[name] = kind
        arrivals = {}
        if "trucks_csv" in d:
            lines = u.parse_csv(d["trucks_csv"], ("id", "t", "eta_m", "dur_m"), 50)
            if lines is None:
                return u.inv(tid, "bad_row")
            for cols in lines:
                trk = u.str_id(cols[0], 32)
                tk = cols[1]
                arr = u.csv_int(cols[2], 0, 1440)
                dur = u.csv_int(cols[3], 1, 720)
                if trk is None or tk not in ("d", "r") or arr is None or dur is None or trk in arrivals:
                    return u.inv(tid, "bad_row")
                arrivals[trk] = (arr, dur, tk)
        else:
            tr_list = d["trucks"]
            if type(tr_list) is not list or not (1 <= len(tr_list) <= 50):
                return u.inv(tid, "bad_row")
            for rec in tr_list:
                if type(rec) is not dict or set(rec.keys()) != {"id", "t", "eta_m", "dur_m"}:
                    return u.inv(tid, "bad_row")
                trk = u.str_id(rec["id"], 32)
                tk = rec["t"]
                arr = u.int_in(rec["eta_m"], 0, 1440)
                dur = u.int_in(rec["dur_m"], 1, 720)
                if trk is None or tk not in ("d", "r") or arr is None or dur is None or trk in arrivals:
                    return u.inv(tid, "bad_row")
                arrivals[trk] = (arr, dur, tk)
        booked = defaultdict(list)
        queue = sorted((v[0], v[1], k, v[2]) for k, v in arrivals.items())
        schedule = []
        worst_wait = 0
        for arr, dur, trk, tk in queue:
            best_rank = None
            best_door = None
            best_start = None
            for dr_name, dr_kind in door_kind.items():
                if tk == "r" and dr_kind != "r":
                    continue
                slots = booked[dr_name]
                cand_start = arr if not slots else max(arr, slots[-1][1] + turn_buf)
                mismatch = 0 if dr_kind == tk else 1
                rank = (cand_start, mismatch, dr_name)
                if best_rank is None or rank < best_rank:
                    best_rank = rank
                    best_door = dr_name
                    best_start = cand_start
            if best_door is None:
                return u.inv(tid, "no_door")
            finish = best_start + dur
            booked[best_door].append((best_start, finish))
            delay = best_start - arr
            worst_wait = delay if delay > worst_wait else worst_wait
            schedule.append({"id": trk, "t": tk, "door": best_door, "start_m": best_start, "end_m": finish, "wait_m": delay})
        for dr_name, slots in booked.items():
            for idx in range(1, len(slots)):
                if slots[idx][0] < slots[idx - 1][1] + turn_buf:
                    return u.inv(tid, "bad_row")
        return {"task_id": tid, "status": "valid", "buf_m": turn_buf, "max_wait_m": worst_wait, "appts": schedule}

    def fn_check_tpl_bill(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        basis = d["mode"]
        unit_rate = u.int_in(d["rate_c"], 0, 10000000)
        billed = u.int_in(d["inv_c"], 0, 10000000000)
        if type(basis) is not str or basis not in ("peak", "avg", "anniv") or unit_rate is None or billed is None:
            return u.inv(tid, "bad_row")
        by_day = {}
        if "snaps_csv" in d:
            table = u.parse_csv(d["snaps_csv"], ("day", "pallets", "anniv"), 50)
            if table is None:
                return u.inv(tid, "bad_row")
            for line in table:
                dval = u.parse_date(line[0])
                cnt = u.csv_int(line[1], 0, 1000000)
                flag = u.csv_bool(line[2])
                if dval is None or cnt is None or flag is None or dval in by_day:
                    return u.inv(tid, "bad_row")
                by_day[dval] = (cnt, flag)
        else:
            seq = d["snaps"]
            if type(seq) is not list or len(seq) < 1 or len(seq) > 50:
                return u.inv(tid, "bad_row")
            for obj in seq:
                if type(obj) is not dict or len(obj) != 3 or "day" not in obj or "pallets" not in obj or "anniv" not in obj:
                    return u.inv(tid, "bad_row")
                dval = u.parse_date(obj["day"])
                cnt = u.int_in(obj["pallets"], 0, 1000000)
                flag = obj["anniv"]
                if dval is None or cnt is None or type(flag) is not bool or dval in by_day:
                    return u.inv(tid, "bad_row")
                by_day[dval] = (cnt, flag)
        vals = [by_day[k][0] for k in sorted(by_day)]
        ann_vals = [by_day[k][0] for k in sorted(by_day) if by_day[k][1]]
        n_days = len(vals)
        hi_p = max(vals)
        tot_p = sum(vals)
        tot_ann = sum(ann_vals)
        c_peak = hi_p * unit_rate
        c_avg = round(Fraction(tot_p * unit_rate, n_days))
        c_ann = tot_ann * unit_rate
        lookup = {"peak": c_peak, "avg": c_avg, "anniv": c_ann}
        expected = lookup[basis]
        diff = billed - expected
        return {
            "task_id": tid, "status": "valid", "days": n_days, "peak_p": hi_p,
            "sum_p": tot_p, "anniv_p": tot_ann, "peak_c": c_peak, "avg_c": c_avg,
            "anniv_c": c_ann, "exp_c": expected, "inv_c": billed, "var_c": diff, "match": billed == expected,
        }

    def fn_check_split_aud(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        rlist = d["rules"]
        if type(rlist) is not list or len(rlist) < 1 or len(rlist) > 20:
            return u.inv(tid, "bad_row")
        contract = {}
        for entry in rlist:
            if type(entry) is not dict or len(entry) != 3 or any(k not in entry for k in ("cmd", "p_sup", "tgt_bps")):
                return u.inv(tid, "bad_row")
            cid = u.str_id(entry["cmd"], 32)
            prim = u.str_id(entry["p_sup"], 32)
            tbps = u.int_in(entry["tgt_bps"], 0, 10000)
            if cid is None or prim is None or tbps is None or cid in contract:
                return u.inv(tid, "bad_row")
            contract[cid] = (prim, tbps)
        grouped = defaultdict(list)
        if "pos_csv" in d:
            matrix = u.parse_csv(d["pos_csv"], ("cmd", "sup", "qty", "unit_c"), 50)
            if matrix is None:
                return u.inv(tid, "bad_row")
            for line in matrix:
                cid = u.str_id(line[0], 32)
                sup = u.str_id(line[1], 32)
                q = u.csv_int(line[2], 1, 1000000)
                p = u.csv_int(line[3], 0, 10000000)
                if cid is None or sup is None or q is None or p is None or cid not in contract:
                    return u.inv(tid, "bad_row")
                grouped[cid].append((sup, q, p))
        else:
            plist = d["pos"]
            if type(plist) is not list or len(plist) < 1 or len(plist) > 50:
                return u.inv(tid, "bad_row")
            for po in plist:
                if type(po) is not dict or set(po.keys()) != {"cmd", "sup", "qty", "unit_c"}:
                    return u.inv(tid, "bad_row")
                cid = u.str_id(po["cmd"], 32)
                sup = u.str_id(po["sup"], 32)
                q = u.int_in(po["qty"], 1, 1000000)
                p = u.int_in(po["unit_c"], 0, 10000000)
                if cid is None or sup is None or q is None or p is None or cid not in contract:
                    return u.inv(tid, "bad_row")
                grouped[cid].append((sup, q, p))
        audit = []
        flagged = False
        for cid in sorted(contract.keys()):
            lines = grouped.get(cid)
            if not lines:
                return u.inv(tid, "bad_row")
            prim, tbps = contract[cid]
            pq = sum(q for s, q, _p in lines if s == prim)
            tq = sum(q for _s, q, _p in lines)
            ps = sum(q * p for s, q, p in lines if s == prim)
            ts = sum(q * p for _s, q, p in lines)
            ubps = round(Fraction(pq * 10000, tq))
            udev = ubps - tbps
            udr = not tbps - 500 <= Fraction(pq * 10000, tq) <= tbps + 500
            if ts == 0:
                cbps, cdev, cdr = None, None, False
            else:
                cbps = round(Fraction(ps * 10000, ts))
                cdev = cbps - tbps
                cdr = not tbps - 500 <= Fraction(ps * 10000, ts) <= tbps + 500
            hit = udr or cdr
            flagged = flagged or hit
            audit.append({
                "cmd": cid, "tgt_bps": tbps, "p_qty": pq, "tot_qty": tq,
                "u_bps": ubps, "u_dev_bps": udev, "u_drift": udr,
                "p_c": ps, "tot_c": ts, "c_bps": cbps, "c_dev_bps": cdev,
                "c_drift": cdr, "drift": hit,
            })
        return {"task_id": tid, "status": "valid", "band_bps": 500, "any_drift": flagged, "rows": audit}

    def fn_check_dun_burn(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        ld = u.int_in(d["lead_d"], 0, 365)
        wd = u.int_in(d["win_d"], 1, 365)
        if ld is None or wd is None:
            return u.inv(tid, "bad_row")
        if type(d["orders"]) is not list or type(d["cartons"]) is not list or type(d["stock"]) is not dict:
            return u.inv(tid, "bad_row")
        if not (1 <= len(d["orders"]) <= 50) or not (1 <= len(d["cartons"]) <= 30):
            return u.inv(tid, "bad_row")
        inv = d["stock"]
        if len(inv) != 4 or any(k not in inv for k in ("box", "tape", "void", "r_in")):
            return u.inv(tid, "bad_row")
        on_tape = u.int_in(inv["tape"], 0, 100000)
        on_void = u.int_in(inv["void"], 0, 1000000)
        roll_len = u.int_in(inv["r_in"], 1, 100000)
        box_inv = inv["box"]
        if None in (on_tape, on_void, roll_len) or type(box_inv) is not dict or len(box_inv) > 30:
            return u.inv(tid, "bad_row")
        stock_b = {}
        for k, v in box_inv.items():
            kk = u.str_id(k, 32)
            vv = u.int_in(v, 0, 1000000)
            if kk is None or vv is None:
                return u.inv(tid, "bad_row")
            stock_b[kk] = vv
        spec = {}
        for c in d["cartons"]:
            if type(c) is not dict or len(c) != 5 or any(f not in c for f in ("sku", "box", "cap", "t_in", "v_cf")):
                return u.inv(tid, "bad_row")
            s = u.str_id(c["sku"], 32)
            b = u.str_id(c["box"], 32)
            cp = u.int_in(c["cap"], 1, 10000)
            ti = u.int_in(c["t_in"], 0, 10000)
            vc = u.int_in(c["v_cf"], 0, 1000)
            if None in (s, b, cp, ti, vc) or s in spec:
                return u.inv(tid, "bad_row")
            spec[s] = (b, cp, ti, vc)
        demand = defaultdict(int)
        for o in d["orders"]:
            if type(o) is not dict or len(o) != 2 or "sku" not in o or "qty" not in o:
                return u.inv(tid, "bad_row")
            s = u.str_id(o["sku"], 32)
            q = u.int_in(o["qty"], 1, 100000)
            if s is None or q is None or s not in spec:
                return u.inv(tid, "bad_row")
            demand[s] += q
        per_box = defaultdict(int)
        ti_sum = 0
        vc_sum = 0
        for s, q in demand.items():
            b, cp, ti, vc = spec[s]
            dq, dr = divmod(q, cp)
            cnt = dq + (1 if dr else 0)
            per_box[b] += cnt
            ti_sum += cnt * ti
            vc_sum += cnt * vc
        tq, tr = divmod(ti_sum, roll_len)
        rolls_base = tq + (1 if tr else 0)
        ltq, ltr = divmod(ti_sum * ld, wd)
        lt_in = ltq + (1 if ltr else 0)
        lrr, lrm = divmod(lt_in, roll_len)
        rolls_lead = lrr + (1 if lrm else 0)
        lvq, lvr = divmod(vc_sum * ld, wd)
        void_ld = lvq + (1 if lvr else 0)
        out_bn = {}
        out_bl = {}
        out_bo = {}
        need_buy = False
        for b in sorted(per_box.keys()):
            bn = per_box[b]
            bq, br = divmod(bn * ld, wd)
            bl = bq + (1 if br else 0)
            gap = max(bn, bl) - stock_b.get(b, 0)
            bo = gap if gap > 0 else 0
            out_bn[b] = bn
            out_bl[b] = bl
            out_bo[b] = bo
            if bo > 0:
                need_buy = True
        t_gap = max(rolls_base, rolls_lead) - on_tape
        v_gap = max(vc_sum, void_ld) - on_void
        to = t_gap if t_gap > 0 else 0
        vo = v_gap if v_gap > 0 else 0
        if to > 0 or vo > 0:
            need_buy = True
        return {
            "task_id": tid, "status": "valid", "lead_d": ld, "win_d": wd,
            "box_need": out_bn, "box_lead": out_bl, "box_ord": out_bo,
            "tape_need": rolls_base, "tape_lead": rolls_lead, "tape_ord": to,
            "void_need": vc_sum, "void_lead": void_ld, "void_ord": vo,
            "reorder": need_buy,
        }

    CHECK_FNS = {
        "carrier-rate-compare": fn_check_rate_cmp,
        "dock-door-appointment-grid": fn_check_dock_grid,
        "mfg-3pl-storage-snapshot-bill": fn_check_tpl_bill,
        "mfg-dual-source-split-audit": fn_check_split_aud,
        "mfg-dunnage-corrugated-burn": fn_check_dun_burn,
    }
    return CHECK_FNS


def _init_b1():
    from collections import Counter

    from fractions import Fraction

    import itertools

    import math

    from typing import Any


    def fn_check_forecast(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        records: list[tuple[str, int, int, int]] = []
        use_csv = "rows_csv" in d
        if use_csv:
            grid = u.parse_csv(d["rows_csv"], ("sku", "p", "a", "f"), max_rows=50)
            if grid is None:
                return u.inv(tid, "bad_csv")
            idx = 0
            while idx < len(grid):
                ln = grid[idx]
                s_val = u.str_id(ln[0], 40)
                per_val = u.csv_int(ln[1], 1, 1000)
                act_val = u.csv_int(ln[2], 0, 1000000)
                fc_val = u.csv_int(ln[3], 0, 1000000)
                if None in (s_val, per_val, act_val, fc_val):
                    return u.inv(tid, "bad_row")
                records.append((s_val, per_val, act_val, fc_val))
                idx += 1
        else:
            src = d.get("rows")
            if not isinstance(src, list) or len(src) == 0 or len(src) > 50:
                return u.inv(tid, "bad_row")
            exp_keys = frozenset(("sku", "p", "a", "f"))
            for entry in src:
                if type(entry) is not dict or frozenset(entry.keys()) != exp_keys:
                    return u.inv(tid, "bad_row")
                s_val = u.str_id(entry["sku"], 40)
                per_val = u.int_in(entry["p"], 1, 1000)
                act_val = u.int_in(entry["a"], 0, 1000000)
                fc_val = u.int_in(entry["f"], 0, 1000000)
                if None in (s_val, per_val, act_val, fc_val):
                    return u.inv(tid, "bad_row")
                records.append((s_val, per_val, act_val, fc_val))

        lag_lookup: dict[tuple[str, int], int] = {}
        for s_val, per_val, act_val, _ in records:
            key = (s_val, per_val)
            if key in lag_lookup:
                return u.inv(tid, "dup_period")
            lag_lookup[key] = act_val

        tot_act = sum(r[2] for r in records)
        tot_abs = sum(abs(r[3] - r[2]) for r in records)
        tot_sig = sum(r[3] - r[2] for r in records)
        zero_hits = [r[0] for r in records if r[2] == 0]
        nonzero = [r for r in records if r[2] > 0]

        if nonzero:
            denom_lcm = math.lcm(*(r[2] for r in nonzero))
            scaled_sum = sum(abs(r[3] - r[2]) * (denom_lcm // r[2]) for r in nonzero)
            mape_out = u.div_he(scaled_sum * 10000, denom_lcm * len(nonzero))
        else:
            mape_out = None

        pair_cnt = 0
        pair_act = 0
        pair_fc_err = 0
        pair_nv_err = 0
        for s_val, per_val, act_val, fc_val in records:
            prev_key = (s_val, per_val - 1)
            if prev_key in lag_lookup:
                pair_cnt += 1
                pair_act += act_val
                pair_fc_err += abs(fc_val - act_val)
                pair_nv_err += abs(lag_lookup[prev_key] - act_val)

        verdict = "no_baseline"
        fva_fc_bps = None
        fva_nv_bps = None
        fva_delta = None
        if pair_cnt > 0 and pair_act > 0:
            fva_fc_bps = u.div_he(pair_fc_err * 10000, pair_act)
            fva_nv_bps = u.div_he(pair_nv_err * 10000, pair_act)
            diff = pair_nv_err - pair_fc_err
            fva_delta = u.div_he(diff * 10000, pair_act)
            verdict = "added" if diff > 0 else ("destroyed" if diff < 0 else "neutral")

        return {
            "task_id": tid,
            "status": "valid",
            "rows": len(records),
            "zero_actual_rows": len(zero_hits),
            "zero_actual_skus": sorted(set(zero_hits)),
            "sum_actual": tot_act,
            "sum_abs_err": tot_abs,
            "sum_signed_err": tot_sig,
            "mad_x100": u.div_he(tot_abs * 100, len(records)),
            "wape_bps": u.div_he(tot_abs * 10000, tot_act) if tot_act else None,
            "mape_bps": mape_out,
            "bias_bps": u.div_he(tot_sig * 10000, tot_act) if tot_act else None,
            "fva_periods": pair_cnt,
            "fva_fc_wape_bps": fva_fc_bps,
            "fva_naive_wape_bps": fva_nv_bps,
            "fva_wape_bps": fva_delta,
            "fva_verdict": verdict,
        }

    def fn_check_kanban(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        bounds = {
            "usage": (1, 100000),
            "lt_days": (1, 365),
            "safety_bps": (0, 10000),
            "bin_qty": (1, 100000),
            "max_bins": (1, 100000),
        }
        vals: dict[str, int] = {}
        for k, (lo, hi) in bounds.items():
            parsed = u.int_in(d.get(k), lo, hi)
            if parsed is None:
                return u.inv(tid, "bad_num")
            vals[k] = parsed

        floor_raw = d.get("min_bins")
        floor_bins = 1 if floor_raw is None else u.int_in(floor_raw, 0, 100000)
        if floor_bins is None:
            return u.inv(tid, "bad_num")
        if floor_bins > vals["max_bins"]:
            return u.inv(tid, "bad_shelf")

        safety_mult = Fraction(10000 + vals["safety_bps"], 10000)
        demand_frac = Fraction(vals["usage"] * vals["lt_days"], 1) * safety_mult
        ratio = demand_frac / vals["bin_qty"]
        q, rem = divmod(ratio.numerator, ratio.denominator)
        card_count = q + (1 if rem != 0 else 0)
        if not ((card_count - 1) * ratio.denominator < ratio.numerator <= card_count * ratio.denominator):
            return u.inv(tid, "bad_num")

        headroom = vals["max_bins"] - card_count
        shortfall = floor_bins - card_count
        status_label = "over" if headroom < 0 else ("under" if shortfall > 0 else "fit")

        return {
            "task_id": tid,
            "status": "valid",
            "cards": card_count,
            "req_qty": u.div_he(demand_frac.numerator, demand_frac.denominator),
            "loop_qty": card_count * vals["bin_qty"],
            "min_bins": floor_bins,
            "max_bins": vals["max_bins"],
            "fits_shelf": status_label == "fit",
            "shelf_status": status_label,
            "spare_bins": headroom,
            "gap_to_min": shortfall if shortfall > 0 else 0,
        }

    def fn_check_kitting(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        order_id = u.str_id(d.get("wo"), 40)
        build_qty = u.int_in(d.get("kit_qty"), 1, 10000)
        parent_lot = u.str_id(d.get("fin_lot"), 40)
        bom_rows = d.get("bom")
        lot_rows = d.get("lots")
        if None in (order_id, build_qty, parent_lot):
            return u.inv(tid, "bad_hdr")
        if not isinstance(bom_rows, list) or not (1 <= len(bom_rows) <= 30):
            return u.inv(tid, "bad_bom")
        if not isinstance(lot_rows, list) or not (1 <= len(lot_rows) <= 50):
            return u.inv(tid, "bad_lots")

        remaining: Counter[str] = Counter()
        target_qty: dict[str, int] = {}
        for rec in bom_rows:
            if type(rec) is not dict or len(rec) != 2 or "part" not in rec or "per" not in rec:
                return u.inv(tid, "bad_bom")
            pid = u.str_id(rec["part"], 40)
            mult = u.int_in(rec["per"], 1, 10000)
            if pid is None or mult is None:
                return u.inv(tid, "bad_bom")
            if pid in target_qty:
                return u.inv(tid, "dup_part")
            need = build_qty * mult
            target_qty[pid] = need
            remaining[pid] = need

        links: dict[tuple[str, str], int] = {}
        per_part_lots: Counter[str] = Counter()
        for rec in lot_rows:
            if type(rec) is not dict or len(rec) != 3 or "part" not in rec or "lot" not in rec or "qty" not in rec:
                return u.inv(tid, "bad_lots")
            pid = u.str_id(rec["part"], 40)
            lid = u.str_id(rec["lot"], 40)
            amt = u.int_in(rec["qty"], 1, 1000000)
            if None in (pid, lid, amt):
                return u.inv(tid, "bad_lots")
            if pid not in target_qty:
                return u.inv(tid, "unknown_part")
            if lid == parent_lot:
                return u.inv(tid, "self_lot")
            pair = (pid, lid)
            if pair in links:
                return u.inv(tid, "dup_lot")
            links[pair] = amt
            remaining[pid] -= amt
            per_part_lots[pid] += 1

        if any(v != 0 for v in remaining.values()):
            return u.inv(tid, "qty_mismatch")

        summary_rows = [
            {"part": pid, "req": target_qty[pid], "used": target_qty[pid] - remaining[pid], "lots": per_part_lots[pid]}
            for pid in sorted(target_qty.keys())
        ]
        genealogy_rows = [
            {"parent": parent_lot, "part": pid, "child": lid, "qty": links[(pid, lid)]}
            for pid, lid in sorted(links.keys())
        ]

        return {
            "task_id": tid,
            "status": "valid",
            "wo": order_id,
            "fin_lot": parent_lot,
            "kit_qty": build_qty,
            "part_count": len(target_qty),
            "lot_count": len(genealogy_rows),
            "total_backflush": sum(links.values()),
            "backflush": summary_rows,
            "genealogy": genealogy_rows,
        }

    def fn_check_mrp(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        part_code = u.str_id(d.get("sku"), 40)
        start_oh = u.int_in(d.get("oh"), 0, 1000000)
        floor_ss = u.int_in(d.get("ss"), 0, 1000000)
        lot_mult = u.int_in(d.get("lot"), 1, 1000000)
        lead_t = u.int_in(d.get("lt"), 0, 24)
        g_raw = d.get("gross")
        p_raw = d.get("po")
        if part_code is None or start_oh is None or floor_ss is None or lot_mult is None or lead_t is None:
            return u.inv(tid, "bad_num")
        if type(g_raw) is not list or type(p_raw) is not list or len(g_raw) == 0 or len(g_raw) > 24:
            return u.inv(tid, "bad_list")
        if len(p_raw) != len(g_raw):
            return u.inv(tid, "len_mismatch")

        demand_seq: list[int] = []
        open_seq: list[int] = []
        for k in range(len(g_raw)):
            dv = u.int_in(g_raw[k], 0, 1000000)
            ov = u.int_in(p_raw[k], 0, 1000000)
            if dv is None or ov is None:
                return u.inv(tid, "bad_list")
            demand_seq.append(dv)
            open_seq.append(ov)

        running = start_oh
        cum_g = 0
        cum_p = 0
        cum_rcpt = 0
        table: list[dict[str, Any]] = []
        all_releases: list[dict[str, Any]] = []

        for bucket, (dem, sched) in enumerate(zip(demand_seq, open_seq), start=1):
            beg = running
            proj = beg + sched - dem
            short = floor_ss - proj
            if short > 0:
                q, rem = divmod(short, lot_mult)
                order_qty = (q + (1 if rem else 0)) * lot_mult
                rel_bucket = bucket - lead_t
                all_releases.append({"qty": order_qty, "due_p": bucket, "rel_p": rel_bucket, "past_due": rel_bucket <= 0})
            else:
                short = 0
                order_qty = 0
            running = proj + order_qty
            cum_g += dem
            cum_p += sched
            cum_rcpt += order_qty
            if start_oh + cum_p + cum_rcpt - cum_g != running:
                return u.inv(tid, "bad_num")
            table.append({"p": bucket, "beg": beg, "po": sched, "gross": dem, "net": short, "rcpt": order_qty, "end": running})

        in_horizon = [x for x in all_releases if not x["past_due"]]
        before_horizon = [x for x in all_releases if x["past_due"]]

        return {
            "task_id": tid,
            "status": "valid",
            "sku": part_code,
            "ending_oh": running,
            "total_gross": cum_g,
            "total_po": cum_p,
            "total_planned": cum_rcpt,
            "has_past_due": bool(before_horizon),
            "horizon_releases": in_horizon,
            "past_due_releases": before_horizon,
            "periods": table,
        }

    def fn_check_carton(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
        margin = u.int_in(d.get("pad"), 0, 20)
        div_in = d.get("dim_div")
        divisor = 5 if div_in is None else u.int_in(div_in, 1, 100)
        cargo = d.get("items")
        suite = d.get("boxes")
        if margin is None or divisor is None:
            return u.inv(tid, "bad_num")
        if not isinstance(cargo, list) or not (1 <= len(cargo) <= 6):
            return u.inv(tid, "bad_item")
        if not isinstance(suite, list) or not (1 <= len(suite) <= 10):
            return u.inv(tid, "bad_box")

        item_dims: list[tuple[int, int, int]] = []
        item_mass = 0
        item_keys = frozenset(("l", "w", "h", "wt"))
        for row in cargo:
            if type(row) is not dict or frozenset(row.keys()) != item_keys:
                return u.inv(tid, "bad_item")
            a = u.int_in(row["l"], 1, 200)
            b = u.int_in(row["w"], 1, 200)
            c = u.int_in(row["h"], 1, 200)
            w = u.int_in(row["wt"], 1, 50000)
            if None in (a, b, c, w):
                return u.inv(tid, "bad_item")
            item_dims.append((a, b, c))
            item_mass += w

        base_keys = frozenset(("id", "kind", "l", "w", "h", "tare"))
        opt_keys = frozenset(("id", "kind", "l", "w", "h", "tare", "max_wt"))
        seen: set[str] = set()
        best: dict[str, Any] | None = None
        best_rank: tuple[int, int, str] | None = None

        for bx in suite:
            if type(bx) is not dict:
                return u.inv(tid, "bad_box")
            bk = frozenset(bx.keys())
            if bk != base_keys and bk != opt_keys:
                return u.inv(tid, "bad_box")
            name = u.str_id(bx["id"], 40)
            btype = bx["kind"]
            dx = u.int_in(bx["l"], 1, 300)
            dy = u.int_in(bx["w"], 1, 300)
            dz = u.int_in(bx["h"], 1, 300)
            tare_g = u.int_in(bx["tare"], 0, 10000)
            cap_raw = bx.get("max_wt")
            cap_g = 50000 if cap_raw is None else u.int_in(cap_raw, 1, 100000)
            if name is None or btype not in ("mailer", "corrugated") or None in (dx, dy, dz, tare_g, cap_g):
                return u.inv(tid, "bad_box")
            if name in seen:
                return u.inv(tid, "dup_box")
            seen.add(name)

            eff = [dx - 2 * margin, dy - 2 * margin, dz - 2 * margin]
            if min(eff) <= 0:
                continue
            gross_g = item_mass + tare_g
            if gross_g > cap_g:
                continue

            placed = False
            for px, py, pz in itertools.permutations(eff):
                stack_h = 0
                possible = True
                for dims in item_dims:
                    valid_heights = [oz for ox, oy, oz in itertools.permutations(dims) if ox <= px and oy <= py]
                    if not valid_heights:
                        possible = False
                        break
                    stack_h += min(valid_heights)
                if possible and stack_h <= pz:
                    placed = True
                    break
            if not placed:
                continue

            cube = dx * dy * dz
            q, rem = divmod(cube, divisor)
            dim_wt = q + (1 if rem else 0)
            bill_wt = gross_g if gross_g >= dim_wt else dim_wt
            rank = (bill_wt, cube, name)
            if best_rank is None or rank < best_rank:
                best_rank = rank
                best = {
                    "task_id": tid,
                    "status": "valid",
                    "model": "axis_aligned_stack_6rot_v1",
                    "box_id": name,
                    "kind": btype,
                    "pad_cm": margin,
                    "dim_div": divisor,
                    "inner_eff": eff,
                    "outer_vol": cube,
                    "actual_g": gross_g,
                    "dim_g": dim_wt,
                    "charge_g": bill_wt,
                    "bill_basis": "dim" if dim_wt > gross_g else "actual",
                }

        return u.inv(tid, "no_box_fit") if best is None else best

    CHECK_FNS = {
        "mfg-forecast-wape-mape-bias": fn_check_forecast,
        "mfg-kanban-loop-card-sizing": fn_check_kanban,
        "mfg-kitting-workorder-genealogy": fn_check_kitting,
        "mfg-mrp-net-req-explosion": fn_check_mrp,
        "mfg-order-cartonization-opt": fn_check_carton,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Shipment batch + carrier rate tables to cheapest-eligible carrier CSV": "carrier-rate-compare",
  "Inbound truck ETA & unload-duration CSV to conflict-free dock schedule": "dock-door-appointment-grid",
  "Daily WMS pallet/bin snapshot CSV + 3PL rate card to storage invoice audit": "mfg-3pl-storage-snapshot-bill",
  "Contracted 70/30 dual-source rules + PO history CSV to allocation drift audit": "mfg-dual-source-split-audit",
  "Open order backlog + cartonization map to corrugated & void-fill reorder plan": "mfg-dunnage-corrugated-burn",
  "Historical demand vs forecast CSV to WAPE, MAPE, MAD, Bias & FVA scorecard": "mfg-forecast-wape-mape-bias",
  "Line daily usage, replenishment lead time & bin pack to Kanban card count": "mfg-kanban-loop-card-sizing",
  "Warehouse kitting orders + component lots to backflush & finished-lot trace": "mfg-kitting-workorder-genealogy",
  "Time-phased gross demand + open POs + on-hand to MRP planned-order table": "mfg-mrp-net-req-explosion",
  "Multi-item order dimensions + box suite to minimal-DIM cartonization manifest": "mfg-order-cartonization-opt"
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
                return ["FIX: unknown workflow slug. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow slug; match the opening Subject/Ticket/Memo/Work Request title line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or renamed bullet key, or wrong JSON type.{cnt_hint} Copy ONLY the exact bullet keys from the memo; never invent keys from the title."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY bullet from the memo verbatim."]
        return [f"FIX: extracted payload disagrees with the memo bullets.{cnt_hint} Copy every bullet key and value verbatim without inventing, dropping, renaming, or reformatting."]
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
