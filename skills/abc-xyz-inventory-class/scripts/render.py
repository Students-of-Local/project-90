#!/usr/bin/env python3
"""Deterministic renderer for abc-xyz-inventory-class (4 inventory standards)."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

ROUTE_MAP: dict[str, str] = {
    "abc-xyz-inventory-class": "abc_xyz",
    "cold-chain-temp-audit": "cold_chain",
    "landed-cost-import-calc": "landed_cost",
    "warehouse-slotting-velocity": "warehouse_slot",
}

_NUM_RE = re.compile(r"^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE]([+-]?\d{1,3}))?$", re.ASCII)


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dup, parse_constant=_no_const, parse_int=_parse_int)


def _inv(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _rows_shape_ok(rows: Any, keys: set[str]) -> bool:
    return type(rows) is not list or all(type(r) is dict and set(r) == keys for r in rows)


# --- Independent strict RFC-4180 multi-line CSV parser (preserves quoted LF/CRLF verbatim) ---
def _parse_csv_table(text: Any) -> tuple[list[str], list[list[str]]] | None:
    if type(text) is not str or not text or len(text) > 65536 or "\x00" in text:
        return None
    n = len(text)
    i = 0
    rows: list[list[str]] = []
    while i < n:
        row: list[str] = []
        while True:
            if i < n and text[i] == '"':
                i += 1
                buf: list[str] = []
                closed = False
                while i < n:
                    ch = text[i]
                    if ch == '"':
                        if i + 1 < n and text[i + 1] == '"':
                            buf.append('"')
                            i += 2
                        else:
                            i += 1
                            closed = True
                            break
                    elif ch == "\r":
                        if i + 1 < n and text[i + 1] == "\n":
                            buf.append("\r\n")
                            i += 2
                        else:
                            return None
                    else:
                        buf.append(ch)
                        i += 1
                if not closed:
                    return None
                row.append("".join(buf))
                if i == n:
                    break
                if text[i] == ",":
                    i += 1
                    continue
                if text[i] == "\r":
                    if i + 1 < n and text[i + 1] == "\n":
                        i += 2
                        break
                    return None
                if text[i] == "\n":
                    i += 1
                    break
                return None
            else:
                start = i
                while i < n and text[i] not in (",", "\n", "\r"):
                    if text[i] == '"':
                        return None
                    i += 1
                row.append(text[start:i])
                if i == n:
                    break
                if text[i] == ",":
                    i += 1
                    continue
                if text[i] == "\r":
                    if i + 1 < n and text[i + 1] == "\n":
                        i += 2
                        break
                    return None
                if text[i] == "\n":
                    i += 1
                    break
                return None
        rows.append(row)
        if len(rows) > 201:
            return None
    if not (2 <= len(rows) <= 201):
        return None
    hdr = rows[0]
    if not hdr or any(len(r) != len(hdr) for r in rows[1:]):
        return None
    return hdr, rows[1:]


def _p_bool(s: str) -> bool:
    if s == "true":
        return True
    if s == "false":
        return False
    raise ValueError("bad bool")


def _p_uint(s: str) -> int:
    if not s or len(s) > 12 or not s.isascii() or not s.isdigit() or (len(s) > 1 and s[0] == "0"):
        raise ValueError("bad uint")
    return int(s)


def _p_frac(s: str) -> Fraction:
    if not s or len(s) > 32:
        raise ValueError("bad num")
    m = _NUM_RE.fullmatch(s)
    if not m:
        raise ValueError("bad num")
    if m.group(1) is not None and abs(int(m.group(1))) > 100:
        raise ValueError("exp overflow")
    return Fraction(s)


# =====================================================================
# Solver 1: abc-xyz-inventory-class (from verified stock-abc.artifact)
# =====================================================================
def abc_require_id(value: Any) -> str:
    if type(value) is not str or not value or value != value.strip() or len(value) > 64:
        raise ValueError("invalid id")
    return value


def abc_require_int(value: Any) -> int:
    if type(value) is not int or value < 0 or value > 1000000:
        raise ValueError("invalid int")
    return value


def abc_require_number(value: Any) -> Fraction:
    if type(value) is bool:
        raise ValueError("boolean is not a number")
    if type(value) is Fraction:
        number = value
    elif type(value) is int:
        number = Fraction(value)
    elif type(value) is float:
        if not math.isfinite(value):
            raise ValueError("number must be finite")
        number = Fraction(str(value))
    else:
        raise ValueError("expected number")
    if number < 0 or number > 1000000:
        raise ValueError("number out of range")
    return number


def abc_solve(p: dict[str, Any]) -> dict[str, Any]:
    if type(p) is not dict or set(p.keys()) != {"skus"}:
        raise ValueError("payload must contain only skus")
    skus = p["skus"]
    if type(skus) is not list or not (1 <= len(skus) <= 200):
        raise ValueError("skus must be 1..200")
    items = []
    seen = set()
    for entry in skus:
        if type(entry) is not dict or set(entry.keys()) != {"id", "spend_cents", "cv_bp"}:
            raise ValueError("sku must have exact keys")
        sku_id = abc_require_id(entry["id"])
        if sku_id in seen:
            raise ValueError("duplicate id")
        seen.add(sku_id)
        spend = abc_require_int(entry["spend_cents"])
        cv_bp = abc_require_number(entry["cv_bp"])
        items.append((sku_id, spend, cv_bp))
    total = sum(spend for _, spend, _ in items)
    if total <= 0:
        raise ValueError("total spend must be positive")
    ordered = sorted(items, key=lambda item: (-item[1], item[0]))
    rows = []
    tier_cents = {"A": 0, "B": 0, "C": 0}
    cumulative = 0
    for sku_id, spend, cv_bp in ordered:
        before = cumulative
        if spend == 0:
            abc = "C"
        elif before * 100 < total * 80:
            abc = "A"
        elif before * 100 < total * 95:
            abc = "B"
        else:
            abc = "C"
        xyz = "X" if cv_bp <= 2500 else ("Y" if cv_bp <= 5000 else "Z")
        cumulative += spend
        tier_cents[abc] += spend
        rows.append({"id": sku_id, "abc": abc, "xyz": xyz, "cumulative_cents": cumulative})
    return {"rows": rows, "total_cents": total, "tier_cents": tier_cents}


# =====================================================================
# Solver 2: cold-chain-temp-audit (from verified stock-temp.artifact)
# =====================================================================
def temp_number(value: Any) -> Fraction:
    if type(value) is Fraction:
        fraction = value
    elif isinstance(value, bool) or type(value) not in (int, float):
        raise ValueError("expected finite number")
    else:
        if type(value) is float and not math.isfinite(value):
            raise ValueError("non-finite number")
        fraction = Fraction(str(value))
    if abs(fraction) > 1000000:
        raise ValueError("number out of range")
    return fraction


def temp_integer(value: Any) -> int:
    if isinstance(value, bool) or type(value) is not int or value < 0 or value > 1000000:
        raise ValueError("invalid integer")
    return value


def temp_solve(p: dict[str, Any]) -> dict[str, Any]:
    if type(p) is not dict or set(p.keys()) != {"min_c", "max_c", "end_minute", "readings"}:
        raise ValueError("payload keys mismatch")
    min_c = temp_number(p["min_c"])
    max_c = temp_number(p["max_c"])
    if min_c > max_c:
        raise ValueError("min_c exceeds max_c")
    end_minute = temp_integer(p["end_minute"])
    readings = p["readings"]
    if type(readings) is not list or not (1 <= len(readings) <= 200):
        raise ValueError("readings must be 1..200")
    parsed = []
    previous_minute = None
    for row in readings:
        if type(row) is not dict or set(row.keys()) != {"minute", "celsius"}:
            raise ValueError("invalid reading row")
        minute = temp_integer(row["minute"])
        if previous_minute is not None and minute <= previous_minute:
            raise ValueError("minutes must strictly increase")
        celsius = temp_number(row["celsius"])
        parsed.append((minute, celsius))
        previous_minute = minute
    if end_minute <= parsed[-1][0]:
        raise ValueError("end_minute must be after last reading")
    minutes_out = 0
    runs: list[dict[str, int]] = []
    for index, (minute, celsius) in enumerate(parsed):
        next_minute = parsed[index + 1][0] if index + 1 < len(parsed) else end_minute
        if celsius < min_c or celsius > max_c:
            minutes_out += next_minute - minute
            if runs and runs[-1]["end"] == minute:
                runs[-1]["end"] = next_minute
                runs[-1]["count"] += 1
            else:
                runs.append({"start": minute, "end": next_minute, "count": 1})
    return {"minutes_out": minutes_out, "monitored_minutes": end_minute - parsed[0][0], "runs": runs}


# =====================================================================
# Solver 3: landed-cost-import-calc (from verified stock-land.artifact)
# =====================================================================
def land_int(value: Any, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum or value > maximum:
        raise ValueError("invalid integer")
    return value


def land_text(value: Any) -> str:
    if not isinstance(value, str) or not value or value != value.strip() or len(value) > 64:
        raise ValueError("invalid string")
    return value


def land_solve(p: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(p, dict) or set(p.keys()) != {"basis", "freight_cents", "items"}:
        raise ValueError("wrong keys")
    basis = p["basis"]
    if not isinstance(basis, str) or basis not in ("volume", "weight"):
        raise ValueError("invalid basis")
    freight_cents = land_int(p["freight_cents"], 0, 1000000)
    items = p["items"]
    if not isinstance(items, list) or not (1 <= len(items) <= 200):
        raise ValueError("invalid items")
    parsed = []
    seen = set()
    for item in items:
        if not isinstance(item, dict) or set(item.keys()) != {"id", "goods_cents", "volume", "weight", "duty_bp"}:
            raise ValueError("invalid item")
        item_id = land_text(item["id"])
        if item_id in seen:
            raise ValueError("duplicate id")
        seen.add(item_id)
        parsed.append((
            item_id,
            land_int(item["goods_cents"], 0, 1000000),
            land_int(item["volume"], 1, 1000000),
            land_int(item["weight"], 1, 1000000),
            land_int(item["duty_bp"], 0, 10000),
        ))
    total_basis = sum(v if basis == "volume" else w for _, _, v, w, _ in parsed)
    shares = []
    for item_id, goods_cents, volume, weight, duty_bp in parsed:
        item_basis = volume if basis == "volume" else weight
        floor_share, remainder = divmod(freight_cents * item_basis, total_basis)
        duty_cents = int(round(Fraction(goods_cents * duty_bp, 10000)))
        shares.append({"id": item_id, "goods_cents": goods_cents, "freight_cents": floor_share, "duty_cents": duty_cents, "remainder": remainder})
    remaining = freight_cents - sum(row["freight_cents"] for row in shares)
    for row in sorted(shares, key=lambda r: (-r["remainder"], r["id"]))[:remaining]:
        row["freight_cents"] += 1
    rows = []
    tg = td = tl = 0
    for row in sorted(shares, key=lambda r: r["id"]):
        gc, fr, du = row["goods_cents"], row["freight_cents"], row["duty_cents"]
        lc = gc + fr + du
        tg += gc; td += du; tl += lc
        rows.append({"id": row["id"], "freight_cents": fr, "duty_cents": du, "landed_cents": lc})
    return {"rows": rows, "total_goods_cents": tg, "total_duty_cents": td, "total_landed_cents": tl}


# =====================================================================
# Solver 4: warehouse-slotting-velocity (from verified stock-slot.artifact)
# =====================================================================
def _slot_require_dict(value: Any, keys: set[str]) -> dict[str, Any]:
    if type(value) is not dict or set(value) != keys:
        raise ValueError("invalid object keys")
    return value


def _slot_require_list(value: Any) -> list[Any]:
    if type(value) is not list or not (1 <= len(value) <= 200):
        raise ValueError("invalid list")
    return value


def _slot_require_id(value: Any) -> str:
    if type(value) is not str or not value or value != value.strip() or len(value) > 64:
        raise ValueError("invalid id")
    return value


def _slot_require_int(value: Any, minimum: int) -> int:
    if type(value) is not int or value < minimum or value > 1000000:
        raise ValueError("invalid integer")
    return value


def _slot_require_bool(value: Any) -> bool:
    if type(value) is not bool:
        raise ValueError("invalid boolean")
    return value


def slot_solve(p: dict[str, Any]) -> dict[str, Any]:
    data = _slot_require_dict(p, {"skus", "bins"})
    skus = []
    seen_skus = set()
    for row in _slot_require_list(data["skus"]):
        item = _slot_require_dict(row, {"id", "velocity", "weight", "volume"})
        sku_id = _slot_require_id(item["id"])
        if sku_id in seen_skus:
            raise ValueError("duplicate sku id")
        seen_skus.add(sku_id)
        skus.append((sku_id, _slot_require_int(item["velocity"], 0), _slot_require_int(item["weight"], 1), _slot_require_int(item["volume"], 1)))
    bins = []
    seen_bins = set()
    for row in _slot_require_list(data["bins"]):
        item = _slot_require_dict(row, {"id", "golden", "max_weight", "max_volume"})
        bin_id = _slot_require_id(item["id"])
        if bin_id in seen_bins:
            raise ValueError("duplicate bin id")
        seen_bins.add(bin_id)
        bins.append((bin_id, _slot_require_bool(item["golden"]), _slot_require_int(item["max_weight"], 1), _slot_require_int(item["max_volume"], 1)))
    skus.sort(key=lambda item: (-item[1], item[0]))
    bins.sort(key=lambda item: (not item[1], item[0]))
    used_bins = set()
    assignments = []
    unassigned = []
    for sku_id, _, weight, volume in skus:
        placed = None
        for bin_id, _, max_weight, max_volume in bins:
            if bin_id not in used_bins and weight <= max_weight and volume <= max_volume:
                placed = bin_id
                break
        if placed is None:
            unassigned.append(sku_id)
        else:
            used_bins.add(placed)
            assignments.append({"sku": sku_id, "bin": placed})
    unassigned.sort()
    unused_bins = sorted(bin_id for bin_id, _, _, _ in bins if bin_id not in used_bins)
    return {"assignments": assignments, "unassigned": unassigned, "unused_bins": unused_bins, "complete": not unassigned}


# =====================================================================
# Shape-first CSV/JSON adapters calling verified solvers
# =====================================================================
def _adapt_abc(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"skus", "skus_csv"}):
        return _inv(tid, "bad_shape")
    has_j = "skus" in d and d["skus"] is not None
    has_c = "skus_csv" in d and d["skus_csv"] is not None
    if not has_j and not has_c:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["skus"]}
    if "skus" in d and "skus_csv" in d:
        return _inv(tid, "bad_shape")
    if has_j and not _rows_shape_ok(d["skus"], {"id", "spend_cents", "cv_bp"}):
        return _inv(tid, "bad_shape")
    p_c = _parse_csv_table(d["skus_csv"]) if has_c else None
    if has_c and p_c is not None and p_c[0] != ["id", "spend_cents", "cv_bp"]:
        return _inv(tid, "bad_shape")
    if has_j:
        skus = d["skus"]
    else:
        if p_c is None:
            return _inv(tid, "bad_value")
        try:
            skus = [{"id": r[0], "spend_cents": _p_uint(r[1]), "cv_bp": _p_frac(r[2])} for r in p_c[1]]
        except ValueError:
            return _inv(tid, "bad_value")
    try:
        res = abc_solve({"skus": skus})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


def _adapt_temp(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"min_c", "max_c", "end_minute", "readings", "readings_csv"}):
        return _inv(tid, "bad_shape")
    has_j = "readings" in d and d["readings"] is not None
    has_c = "readings_csv" in d and d["readings_csv"] is not None
    miss = [k for k in ("min_c", "max_c", "end_minute") if k not in d or d[k] is None]
    if not has_j and not has_c:
        miss.append("readings")
    if miss:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}
    if "readings" in d and "readings_csv" in d:
        return _inv(tid, "bad_shape")
    if has_j and not _rows_shape_ok(d["readings"], {"minute", "celsius"}):
        return _inv(tid, "bad_shape")
    p_c = _parse_csv_table(d["readings_csv"]) if has_c else None
    if has_c and p_c is not None and p_c[0] != ["minute", "celsius"]:
        return _inv(tid, "bad_shape")
    if has_j:
        readings = d["readings"]
    else:
        if p_c is None:
            return _inv(tid, "bad_value")
        try:
            readings = [{"minute": _p_uint(r[0]), "celsius": _p_frac(r[1])} for r in p_c[1]]
        except ValueError:
            return _inv(tid, "bad_value")
    try:
        res = temp_solve({"min_c": d["min_c"], "max_c": d["max_c"], "end_minute": d["end_minute"], "readings": readings})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res, "passed": res["minutes_out"] == 0}


def _adapt_land(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"basis", "freight_cents", "items", "items_csv"}):
        return _inv(tid, "bad_shape")
    has_j = "items" in d and d["items"] is not None
    has_c = "items_csv" in d and d["items_csv"] is not None
    miss = [k for k in ("basis", "freight_cents") if k not in d or d[k] is None]
    if not has_j and not has_c:
        miss.append("items")
    if miss:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}
    if "items" in d and "items_csv" in d:
        return _inv(tid, "bad_shape")
    if has_j and not _rows_shape_ok(d["items"], {"id", "goods_cents", "volume", "weight", "duty_bp"}):
        return _inv(tid, "bad_shape")
    p_c = _parse_csv_table(d["items_csv"]) if has_c else None
    if has_c and p_c is not None and p_c[0] != ["id", "goods_cents", "volume", "weight", "duty_bp"]:
        return _inv(tid, "bad_shape")
    if has_j:
        items = d["items"]
    else:
        if p_c is None:
            return _inv(tid, "bad_value")
        try:
            items = [{"id": r[0], "goods_cents": _p_uint(r[1]), "volume": _p_uint(r[2]), "weight": _p_uint(r[3]), "duty_bp": _p_uint(r[4])} for r in p_c[1]]
        except ValueError:
            return _inv(tid, "bad_value")
    try:
        res = land_solve({"basis": d["basis"], "freight_cents": d["freight_cents"], "items": items})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


def _adapt_slot(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"skus", "skus_csv", "bins", "bins_csv"}):
        return _inv(tid, "bad_shape")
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
        return _inv(tid, "bad_shape")
    if has_s and not _rows_shape_ok(d["skus"], {"id", "velocity", "weight", "volume"}):
        return _inv(tid, "bad_shape")
    if has_b and not _rows_shape_ok(d["bins"], {"id", "golden", "max_weight", "max_volume"}):
        return _inv(tid, "bad_shape")
    p_s = _parse_csv_table(d["skus_csv"]) if has_sc else None
    p_b = _parse_csv_table(d["bins_csv"]) if has_bc else None
    if has_sc and p_s is not None and p_s[0] != ["id", "velocity", "weight", "volume"]:
        return _inv(tid, "bad_shape")
    if has_bc and p_b is not None and p_b[0] != ["id", "golden", "max_weight", "max_volume"]:
        return _inv(tid, "bad_shape")
    if has_s:
        skus = d["skus"]
    else:
        if p_s is None:
            return _inv(tid, "bad_value")
        try:
            skus = [{"id": r[0], "velocity": _p_uint(r[1]), "weight": _p_uint(r[2]), "volume": _p_uint(r[3])} for r in p_s[1]]
        except ValueError:
            return _inv(tid, "bad_value")
    if has_b:
        bins = d["bins"]
    else:
        if p_b is None:
            return _inv(tid, "bad_value")
        try:
            bins = [{"id": r[0], "golden": _p_bool(r[1]), "max_weight": _p_uint(r[2]), "max_volume": _p_uint(r[3])} for r in p_b[1]]
        except ValueError:
            return _inv(tid, "bad_value")
    try:
        res = slot_solve({"skus": skus, "bins": bins})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


HANDLERS = {
    "abc-xyz-inventory-class": _adapt_abc,
    "cold-chain-temp-audit": _adapt_temp,
    "landed-cost-import-calc": _adapt_land,
    "warehouse-slotting-velocity": _adapt_slot,
}


def parse_envelope(text: str) -> tuple[str, dict[str, Any]]:
    raw = _loads(text.strip())
    if not isinstance(raw, dict) or set(raw.keys()) != {"handler", "input"}:
        raise ValueError("INVALID_ENVELOPE")
    tid = raw["handler"]
    if not isinstance(tid, str) or tid not in ROUTE_MAP:
        raise ValueError("UNKNOWN_TASK")
    doc = raw["input"]
    if not isinstance(doc, dict) or len(doc) != 1:
        raise ValueError("INVALID_JSON_WRAPPER")
    key = ROUTE_MAP[tid]
    if key not in doc:
        raise ValueError("ROUTE_MISMATCH")
    return tid, doc


def render(text: str) -> str:
    tid, doc = parse_envelope(text)
    payload = doc[ROUTE_MAP[tid]]
    if payload is None:
        req = {
            "abc-xyz-inventory-class": ["skus"],
            "cold-chain-temp-audit": ["end_minute", "max_c", "min_c", "readings"],
            "landed-cost-import-calc": ["basis", "freight_cents", "items"],
            "warehouse-slotting-velocity": ["bins", "skus"],
        }[tid]
        return json.dumps({"task_id": tid, "status": "needs_more_data", "missing": req}, sort_keys=True, separators=(",", ":"))
    if type(payload) is not dict:
        return json.dumps(_inv(tid, "bad_shape"), sort_keys=True, separators=(",", ":"))
    res = HANDLERS[tid](tid, payload)
    return json.dumps(res, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for abc-xyz-inventory-class")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        out = render(raw)
    except Exception as exc:
        sys.stdout.write(f"FIX: RENDER_ERROR: {exc}\n")
        return 1
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
