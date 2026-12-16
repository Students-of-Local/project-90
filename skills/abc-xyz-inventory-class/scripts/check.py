#!/usr/bin/env python3
"""Independent clean-room verifier for abc-xyz-inventory-class (4 inventory standards)."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
import io
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "abc_xyz": "abc-xyz-inventory-class",
    "cold_chain": "cold-chain-temp-audit",
    "landed_cost": "landed-cost-import-calc",
    "warehouse_slot": "warehouse-slotting-velocity",
}

_NUM_RE = re.compile(r"^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE]([+-]?\d{1,3}))?$", re.ASCII)


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_nan(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _safe_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_nan, parse_int=_safe_int)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return math.isfinite(a) and math.isfinite(b) and a == b
    return a == b


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _name(v: Any) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= 64) or v != v.strip():
        return None
    return v


def _ib(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _dec_num(v: Any, lo: Decimal, hi: Decimal) -> Decimal | None:
    if type(v) is int:
        dv = Decimal(v)
    elif type(v) is float and math.isfinite(v):
        dv = Decimal(str(v))
    else:
        return None
    return dv if (lo <= dv <= hi) else None


def _dec_even(num: int, den: int) -> int:
    with localcontext() as ctx:
        ctx.prec = 100
        return int((Decimal(num) / Decimal(den)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def _shape_ok(rows: Any, keys: set[str]) -> bool:
    return type(rows) is not list or all(type(r) is dict and set(r) == keys for r in rows)


def _csv_grammar_ok(text: str) -> bool:
    n = len(text)
    pos = 0
    in_q = False
    at_start = True
    while pos < n:
        ch = text[pos]
        if in_q:
            if ch == '"':
                if pos + 1 < n and text[pos + 1] == '"':
                    pos += 2
                    continue
                in_q = False
                pos += 1
                if pos < n and text[pos] not in (",", "\n", "\r"):
                    return False
                continue
            if ch == "\r":
                if pos + 1 >= n or text[pos + 1] != "\n":
                    return False
                pos += 2
                continue
            pos += 1
        else:
            if ch == '"':
                if not at_start:
                    return False
                in_q = True
                at_start = False
                pos += 1
            elif ch == ",":
                at_start = True
                pos += 1
            elif ch == "\r":
                if pos + 1 >= n or text[pos + 1] != "\n":
                    return False
                at_start = True
                pos += 2
            elif ch == "\n":
                at_start = True
                pos += 1
            else:
                at_start = False
                pos += 1
    return not in_q


def _csv_rows(text: Any) -> tuple[list[str], list[list[str]]] | None:
    if type(text) is not str or not text or len(text) > 65536 or "\x00" in text:
        return None
    if not _csv_grammar_ok(text):
        return None
    try:
        parsed = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error:
        return None
    if not (2 <= len(parsed) <= 201):
        return None
    hdr = parsed[0]
    if not hdr or any(len(r) != len(hdr) for r in parsed[1:]):
        return None
    return hdr, parsed[1:]


def _csv_bool(s: str) -> bool | None:
    return True if s == "true" else (False if s == "false" else None)


def _csv_int(s: str, lo: int, hi: int) -> int | None:
    if not s or len(s) > 12 or not s.isascii() or not s.isdigit() or (len(s) > 1 and s[0] == "0"):
        return None
    v = int(s)
    return v if lo <= v <= hi else None


def _csv_dec(s: str, lo: Decimal, hi: Decimal) -> Decimal | None:
    if not s or len(s) > 32:
        return None
    m = _NUM_RE.fullmatch(s)
    if not m:
        return None
    if m.group(1) is not None and abs(int(m.group(1))) > 100:
        return None
    try:
        dv = Decimal(s)
    except InvalidOperation:
        return None
    if not dv.is_finite():
        return None
    return dv if (lo <= dv <= hi) else None


def _v_abc(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"skus", "skus_csv"}):
        return _bad(tid, "bad_shape")
    has_j = "skus" in d and d["skus"] is not None
    has_c = "skus_csv" in d and d["skus_csv"] is not None
    if not has_j and not has_c:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["skus"]}
    if "skus" in d and "skus_csv" in d:
        return _bad(tid, "bad_shape")
    if has_j and not _shape_ok(d["skus"], {"id", "spend_cents", "cv_bp"}):
        return _bad(tid, "bad_shape")
    p_c = _csv_rows(d["skus_csv"]) if has_c else None
    if has_c and p_c is not None and p_c[0] != ["id", "spend_cents", "cv_bp"]:
        return _bad(tid, "bad_shape")
    items: list[tuple[str, int, Decimal]] = []
    lo0, hi1m = Decimal(0), Decimal(1_000_000)
    if has_j:
        rs = d["skus"]
        if type(rs) is not list or not (1 <= len(rs) <= 200):
            return _bad(tid, "bad_value")
        for x in rs:
            sid, sp, cv = _name(x["id"]), _ib(x["spend_cents"], 0, 1_000_000), _dec_num(x["cv_bp"], lo0, hi1m)
            if sid is None or sp is None or cv is None:
                return _bad(tid, "bad_value")
            items.append((sid, sp, cv))
    else:
        if p_c is None:
            return _bad(tid, "bad_value")
        for r in p_c[1]:
            sid, sp, cv = _name(r[0]), _csv_int(r[1], 0, 1_000_000), _csv_dec(r[2], lo0, hi1m)
            if sid is None or sp is None or cv is None:
                return _bad(tid, "bad_value")
            items.append((sid, sp, cv))
    if len({x[0] for x in items}) != len(items):
        return _bad(tid, "bad_value")
    tot = sum(x[1] for x in items)
    if tot <= 0:
        return _bad(tid, "bad_value")
    items.sort(key=lambda x: (-x[1], x[0]))
    cum = 0
    rows = []
    tiers = {"A": 0, "B": 0, "C": 0}
    c25, c50 = Decimal(2500), Decimal(5000)
    for sid, sp, cv in items:
        if sp == 0:
            abc = "C"
        elif cum * 100 < tot * 80:
            abc = "A"
        elif cum * 100 < tot * 95:
            abc = "B"
        else:
            abc = "C"
        xyz = "X" if cv <= c25 else ("Y" if cv <= c50 else "Z")
        cum += sp
        tiers[abc] += sp
        rows.append({"id": sid, "abc": abc, "xyz": xyz, "cumulative_cents": cum})
    return {"task_id": tid, "status": "valid", "rows": rows, "total_cents": tot, "tier_cents": tiers}


def _v_temp(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"min_c", "max_c", "end_minute", "readings", "readings_csv"}):
        return _bad(tid, "bad_shape")
    has_j = "readings" in d and d["readings"] is not None
    has_c = "readings_csv" in d and d["readings_csv"] is not None
    miss = []
    for k in ("min_c", "max_c", "end_minute"):
        if k not in d or d[k] is None:
            miss.append(k)
    if not has_j and not has_c:
        miss.append("readings")
    if miss:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}
    if "readings" in d and "readings_csv" in d:
        return _bad(tid, "bad_shape")
    if has_j and not _shape_ok(d["readings"], {"minute", "celsius"}):
        return _bad(tid, "bad_shape")
    p_c = _csv_rows(d["readings_csv"]) if has_c else None
    if has_c and p_c is not None and p_c[0] != ["minute", "celsius"]:
        return _bad(tid, "bad_shape")
    lo_m, hi_m = Decimal(-1_000_000), Decimal(1_000_000)
    min_c, max_c, end_m = _dec_num(d["min_c"], lo_m, hi_m), _dec_num(d["max_c"], lo_m, hi_m), _ib(d["end_minute"], 0, 1_000_000)
    if min_c is None or max_c is None or end_m is None or min_c > max_c:
        return _bad(tid, "bad_value")
    rds: list[tuple[int, Decimal]] = []
    if has_j:
        rs = d["readings"]
        if type(rs) is not list or not (1 <= len(rs) <= 200):
            return _bad(tid, "bad_value")
        for x in rs:
            mn, cl = _ib(x["minute"], 0, 1_000_000), _dec_num(x["celsius"], lo_m, hi_m)
            if mn is None or cl is None:
                return _bad(tid, "bad_value")
            rds.append((mn, cl))
    else:
        if p_c is None:
            return _bad(tid, "bad_value")
        for r in p_c[1]:
            mn, cl = _csv_int(r[0], 0, 1_000_000), _csv_dec(r[1], lo_m, hi_m)
            if mn is None or cl is None:
                return _bad(tid, "bad_value")
            rds.append((mn, cl))
    for i in range(1, len(rds)):
        if rds[i][0] <= rds[i - 1][0]:
            return _bad(tid, "bad_value")
    if end_m <= rds[-1][0]:
        return _bad(tid, "bad_value")
    mon = end_m - rds[0][0]
    runs: list[dict[str, int]] = []
    mout = 0
    in_run = False
    r_start = r_cnt = 0
    for idx, (mn, cl) in enumerate(rds):
        nxt = rds[idx + 1][0] if idx + 1 < len(rds) else end_m
        out_of = (cl < min_c) or (cl > max_c)
        if out_of:
            mout += nxt - mn
            if not in_run:
                in_run = True
                r_start = mn
                r_cnt = 1
            else:
                r_cnt += 1
        elif in_run:
            runs.append({"start": r_start, "end": mn, "count": r_cnt})
            in_run = False
    if in_run:
        runs.append({"start": r_start, "end": end_m, "count": r_cnt})
    return {"task_id": tid, "status": "valid", "minutes_out": mout, "monitored_minutes": mon, "runs": runs, "passed": mout == 0}


def _v_land(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"basis", "freight_cents", "items", "items_csv"}):
        return _bad(tid, "bad_shape")
    has_j = "items" in d and d["items"] is not None
    has_c = "items_csv" in d and d["items_csv"] is not None
    miss = []
    for k in ("basis", "freight_cents"):
        if k not in d or d[k] is None:
            miss.append(k)
    if not has_j and not has_c:
        miss.append("items")
    if miss:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}
    if "items" in d and "items_csv" in d:
        return _bad(tid, "bad_shape")
    if has_j and not _shape_ok(d["items"], {"id", "goods_cents", "volume", "weight", "duty_bp"}):
        return _bad(tid, "bad_shape")
    p_c = _csv_rows(d["items_csv"]) if has_c else None
    if has_c and p_c is not None and p_c[0] != ["id", "goods_cents", "volume", "weight", "duty_bp"]:
        return _bad(tid, "bad_shape")
    basis = d["basis"]
    fr = _ib(d["freight_cents"], 0, 1_000_000)
    if type(basis) is not str or basis not in ("volume", "weight") or fr is None:
        return _bad(tid, "bad_value")
    its: list[tuple[str, int, int, int, int]] = []
    if has_j:
        rs = d["items"]
        if type(rs) is not list or not (1 <= len(rs) <= 200):
            return _bad(tid, "bad_value")
        for x in rs:
            iid = _name(x["id"])
            gc, vl, wt, db = _ib(x["goods_cents"], 0, 1_000_000), _ib(x["volume"], 1, 1_000_000), _ib(x["weight"], 1, 1_000_000), _ib(x["duty_bp"], 0, 10000)
            if iid is None or None in (gc, vl, wt, db):
                return _bad(tid, "bad_value")
            assert gc is not None and vl is not None and wt is not None and db is not None
            its.append((iid, gc, vl, wt, db))
    else:
        if p_c is None:
            return _bad(tid, "bad_value")
        for r in p_c[1]:
            iid = _name(r[0])
            gc, vl, wt, db = _csv_int(r[1], 0, 1_000_000), _csv_int(r[2], 1, 1_000_000), _csv_int(r[3], 1, 1_000_000), _csv_int(r[4], 0, 10000)
            if iid is None or None in (gc, vl, wt, db):
                return _bad(tid, "bad_value")
            assert gc is not None and vl is not None and wt is not None and db is not None
            its.append((iid, gc, vl, wt, db))
    if len({x[0] for x in its}) != len(its):
        return _bad(tid, "bad_value")
    its.sort(key=lambda x: x[0])
    tot_b = sum(x[2] if basis == "volume" else x[3] for x in its)
    floors: dict[str, int] = {}
    rems: dict[str, int] = {}
    for iid, _, vl, wt, _ in its:
        bval = vl if basis == "volume" else wt
        floors[iid] = (fr * bval) // tot_b
        rems[iid] = (fr * bval) % tot_b
    left = fr - sum(floors.values())
    for iid in sorted(floors, key=lambda k: (-rems[k], k))[:left]:
        floors[iid] += 1
    rows = []
    tg = td = tl = 0
    for iid, gc, _, _, db in its:
        fc = floors[iid]
        dc = _dec_even(gc * db, 10000)
        lc = gc + fc + dc
        tg += gc; td += dc; tl += lc
        rows.append({"id": iid, "freight_cents": fc, "duty_cents": dc, "landed_cents": lc})
    return {"task_id": tid, "status": "valid", "rows": rows, "total_goods_cents": tg, "total_duty_cents": td, "total_landed_cents": tl}


def _v_slot(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"skus", "skus_csv", "bins", "bins_csv"}):
        return _bad(tid, "bad_shape")
    has_s = "skus" in d and d["skus"] is not None
    has_sc = "skus_csv" in d and d["skus_csv"] is not None
    has_b = "bins" in d and d["bins"] is not None
    has_bc = "bins_csv" in d and d["bins_csv"] is not None
    miss = []
    if not has_s and not has_sc:
        miss.append("skus")
    if not has_b and not has_bc:
        miss.append("bins")
    if miss:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}
    if ("skus" in d and "skus_csv" in d) or ("bins" in d and "bins_csv" in d):
        return _bad(tid, "bad_shape")
    if has_s and not _shape_ok(d["skus"], {"id", "velocity", "weight", "volume"}):
        return _bad(tid, "bad_shape")
    if has_b and not _shape_ok(d["bins"], {"id", "golden", "max_weight", "max_volume"}):
        return _bad(tid, "bad_shape")
    p_s = _csv_rows(d["skus_csv"]) if has_sc else None
    p_b = _csv_rows(d["bins_csv"]) if has_bc else None
    if has_sc and p_s is not None and p_s[0] != ["id", "velocity", "weight", "volume"]:
        return _bad(tid, "bad_shape")
    if has_bc and p_b is not None and p_b[0] != ["id", "golden", "max_weight", "max_volume"]:
        return _bad(tid, "bad_shape")
    skus: list[tuple[str, int, int, int]] = []
    if has_s:
        rs = d["skus"]
        if type(rs) is not list or not (1 <= len(rs) <= 200):
            return _bad(tid, "bad_value")
        for x in rs:
            sid = _name(x["id"])
            vel, wt, vl = _ib(x["velocity"], 0, 1_000_000), _ib(x["weight"], 1, 1_000_000), _ib(x["volume"], 1, 1_000_000)
            if sid is None or None in (vel, wt, vl):
                return _bad(tid, "bad_value")
            assert vel is not None and wt is not None and vl is not None
            skus.append((sid, vel, wt, vl))
    else:
        if p_s is None:
            return _bad(tid, "bad_value")
        for r in p_s[1]:
            sid = _name(r[0])
            vel, wt, vl = _csv_int(r[1], 0, 1_000_000), _csv_int(r[2], 1, 1_000_000), _csv_int(r[3], 1, 1_000_000)
            if sid is None or None in (vel, wt, vl):
                return _bad(tid, "bad_value")
            assert vel is not None and wt is not None and vl is not None
            skus.append((sid, vel, wt, vl))
    bins: list[tuple[str, bool, int, int]] = []
    if has_b:
        rb = d["bins"]
        if type(rb) is not list or not (1 <= len(rb) <= 200):
            return _bad(tid, "bad_value")
        for x in rb:
            bid, gl = _name(x["id"]), x["golden"]
            mw, mv = _ib(x["max_weight"], 1, 1_000_000), _ib(x["max_volume"], 1, 1_000_000)
            if bid is None or type(gl) is not bool or mw is None or mv is None:
                return _bad(tid, "bad_value")
            bins.append((bid, gl, mw, mv))
    else:
        if p_b is None:
            return _bad(tid, "bad_value")
        for r in p_b[1]:
            bid, gl = _name(r[0]), _csv_bool(r[1])
            mw, mv = _csv_int(r[2], 1, 1_000_000), _csv_int(r[3], 1, 1_000_000)
            if bid is None or gl is None or mw is None or mv is None:
                return _bad(tid, "bad_value")
            bins.append((bid, gl, mw, mv))
    if len({x[0] for x in skus}) != len(skus) or len({x[0] for x in bins}) != len(bins):
        return _bad(tid, "bad_value")
    skus.sort(key=lambda x: (-x[1], x[0]))
    bins.sort(key=lambda x: (not x[1], x[0]))
    used: set[str] = set()
    assigns = []
    unass = []
    for sid, _, wt, vl in skus:
        picked = None
        for bid, _, mw, mv in bins:
            if bid not in used and wt <= mw and vl <= mv:
                picked = bid
                break
        if picked is not None:
            used.add(picked)
            assigns.append({"sku": sid, "bin": picked})
        else:
            unass.append(sid)
    unused = sorted(bid for bid, _, _, _ in bins if bid not in used)
    return {"task_id": tid, "status": "valid", "assignments": assigns, "unassigned": sorted(unass), "unused_bins": unused, "complete": not unass}


VERIFIERS = {
    "abc-xyz-inventory-class": _v_abc,
    "cold-chain-temp-audit": _v_temp,
    "landed-cost-import-calc": _v_land,
    "warehouse-slotting-velocity": _v_slot,
}


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input)
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    key = next(iter(doc))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        return None, None
    payload = doc[key]
    if payload is None:
        req = {
            "abc-xyz-inventory-class": ["skus"],
            "cold-chain-temp-audit": ["end_minute", "max_c", "min_c", "readings"],
            "landed-cost-import-calc": ["basis", "freight_cents", "items"],
            "warehouse-slotting-velocity": ["bins", "skus"],
        }[tid]
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": req}
    if type(payload) is not dict:
        return tid, _bad(tid, "bad_shape")
    return tid, VERIFIERS[tid](tid, payload)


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
        return ["FIX: task_id is missing or not in the 4 supported standards."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match the input route tag; check the routing table."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification; copy the entire input verbatim."]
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
    ap = argparse.ArgumentParser(description="Verify abc-xyz-inventory-class output")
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
