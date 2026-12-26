#!/usr/bin/env python3
"""Deterministic domain renderer for n95-vl-04 (13 multimodal-vl workflows + unreadable refusal)."""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

WF_SCHEMA: dict[str, dict[str, str]] = {
    "circuit-breaker-panel-ocr": {"slot": "int", "poles": "int", "amps": "int", "load": "str"},
    "grocery-receipt-unit-price": {"item": "str", "price": "str", "oz": "int", "tax": "str", "total": "str"},
    "multimodal-shipping-scale-ocr": {"weight_oz": "int", "unit": "str", "track12": "str"},
    "ops-vl-auction-catalog-lot-ocr": {"lot": "int", "low": "str", "high": "str"},
    "ops-vl-electrical-meter-kwh-ocr": {"prev_dial": "int", "curr_dial": "int", "usage": "int"},
    "ops-vl-handwritten-inventory-ocr": {"sku": "str", "counted": "int", "expected": "int"},
    "ops-vl-pcb-silkscreen-ocr-bom": {"board": "str", "silk_cnt": "int", "bom_cnt": "int"},
    "ops-vl-restaurant-split-check-ocr": {"sub": "str", "tax": "str", "tip": "str", "diners": "int"},
    "ops-vl-ui-table-pagination-ocr": {"p1_rows": "int", "p2_rows": "int", "overlap": "int", "footer": "int"},
    "ops-vl-water-test-strip-color-ocr": {"ph_x10": "int", "cl_ppm": "int", "hard_ppm": "int"},
    "org-diagram-to-csv": {"parent": "str", "child": "str", "level": "int"},
    "screenshot-code-extract": {"lang": "str", "func": "str", "open_p": "int", "close_p": "int"},
    "vin-door-sticker-ocr": {"vin17": "str", "front_psi": "int", "rear_psi": "int"},
    "unreadable-image": {},
}

_TRANS = {
    "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8,
    "J": 1, "K": 2, "L": 3, "M": 4, "N": 5, "P": 7, "R": 9,
    "S": 2, "T": 3, "U": 4, "V": 5, "W": 6, "X": 7, "Y": 8, "Z": 9,
}
_WTS = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)


def _is_ascii_num(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)


def _clean_str(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in val)


def _check_vin(vin: str) -> bool:
    v = vin.upper()
    if len(v) != 17 or any(ch in "IOQ" for ch in v):
        return False
    acc = 0
    for idx, ch in enumerate(v):
        if "0" <= ch <= "9":
            n = int(ch)
        elif ch in _TRANS:
            n = _TRANS[ch]
        else:
            return False
        acc += n * _WTS[idx]
    rem = acc % 11
    return v[8] == ("X" if rem == 10 else str(rem))


def _parse_usd_cents(val: str) -> int | None:
    s = "".join(val.split()).replace(",", "").removeprefix("$")
    if not s:
        return None
    if "." in s:
        parts = s.split(".")
        if len(parts) != 2 or not _is_ascii_num(parts[0]) or not _is_ascii_num(parts[1]) or len(parts[1]) > 2:
            return None
        cc = int(parts[1]) * 10 if len(parts[1]) == 1 else int(parts[1])
        return int(parts[0]) * 100 + cc
    if not _is_ascii_num(s):
        return None
    return int(s) * 100


def _check_upc12(code: str) -> bool:
    if len(code) != 12 or not _is_ascii_num(code):
        return False
    acc = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(code[:-1]))
    return ((10 - (acc % 10)) % 10) == int(code[-1])


def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    f = payload.get("fields")
    if type(wf) is not str or wf not in WF_SCHEMA:
        return {"task_id": wf if _clean_str(wf) else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(f) is not dict:
        return {"task_id": wf, "status": "invalid", "error": "bad_shape"}
    if wf == "unreadable-image":
        if f:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        return {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}
    req = WF_SCHEMA[wf]
    if set(f.keys()) != set(req.keys()):
        return {"task_id": wf, "status": "invalid", "error": "bad_input"}
    for k, kind in req.items():
        v = f[k]
        if kind == "int" and type(v) is not int:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        if kind == "bool" and type(v) is not bool:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        if kind == "str" and not _clean_str(v):
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
    if wf == "circuit-breaker-panel-ocr":
        sok = 1 <= f["slot"] <= 42
        aok = f["amps"] in (15, 20, 30, 40, 50, 60, 100) and f["poles"] in (1, 2)
        return {"task_id": wf, "status": "valid" if (sok and aok) else "invalid", "slot": f["slot"], "slot_ok": sok, "amps_ok": aok}
    if wf == "grocery-receipt-unit-price":
        pc, tc, totc = _parse_usd_cents(f["price"]), _parse_usd_cents(f["tax"]), _parse_usd_cents(f["total"])
        if pc is None or tc is None or totc is None:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        cpo = pc // max(1, f["oz"])
        ok = (pc + tc) == totc
        return {"task_id": wf, "status": "valid" if ok else "invalid", "item": f["item"], "c_per_oz": cpo, "ok": ok}
    if wf == "multimodal-shipping-scale-ocr":
        tok = _check_upc12(f["track12"])
        return {"task_id": wf, "status": "valid" if tok else "invalid", "weight_oz": f["weight_oz"], "track_ok": tok, "unit": f["unit"].lower()}
    if wf == "ops-vl-auction-catalog-lot-ocr":
        lc, hc = _parse_usd_cents(f["low"]), _parse_usd_cents(f["high"])
        if lc is None or hc is None:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        bok = f["lot"] > 0 and hc >= lc
        return {"task_id": wf, "status": "valid" if bok else "invalid", "lot": f["lot"], "bounds_ok": bok, "mid_c": (lc + hc) // 2}
    if wf == "ops-vl-electrical-meter-kwh-ocr":
        mu = (f["curr_dial"] - f["prev_dial"]) % 100000
        ok = mu == f["usage"]
        return {"task_id": wf, "status": "valid" if ok else "invalid", "mod_usage": mu, "ok": ok}
    if wf == "ops-vl-handwritten-inventory-ocr":
        d = f["counted"] - f["expected"]
        return {"task_id": wf, "status": "valid", "sku": f["sku"], "delta": d, "mismatch": d != 0}
    if wf == "ops-vl-pcb-silkscreen-ocr-bom":
        d = f["silk_cnt"] - f["bom_cnt"]
        return {"task_id": wf, "status": "valid" if d == 0 else "invalid", "board": f["board"], "diff": d, "complete": d == 0}
    if wf == "ops-vl-restaurant-split-check-ocr":
        sc, tc, tipc = _parse_usd_cents(f["sub"]), _parse_usd_cents(f["tax"]), _parse_usd_cents(f["tip"])
        if sc is None or tc is None or tipc is None:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        tot = sc + tc + tipc
        din = max(1, f["diners"])
        return {"task_id": wf, "status": "valid", "total_c": tot, "share_c": tot // din, "rem_c": tot % din}
    if wf == "ops-vl-ui-table-pagination-ocr":
        ded = f["p1_rows"] + f["p2_rows"] - f["overlap"]
        ok = ded == f["footer"]
        return {"task_id": wf, "status": "valid" if ok else "invalid", "dedup_rows": ded, "ok": ok}
    if wf == "ops-vl-water-test-strip-color-ocr":
        ph_ok = 0 <= f["ph_x10"] <= 140
        ppm_ok = f["cl_ppm"] >= 0 and f["hard_ppm"] >= 0
        all_ok = ph_ok and ppm_ok
        return {"task_id": wf, "status": "valid" if all_ok else "invalid", "ph_ok": ph_ok, "ppm_ok": ppm_ok, "all_ok": all_ok}
    if wf == "org-diagram-to-csv":
        ac = f["parent"] != f["child"] and f["level"] >= 1
        return {"task_id": wf, "status": "valid" if ac else "invalid", "edge": f"{f['parent']}->{f['child']}", "acyclic_ok": ac}
    if wf == "screenshot-code-extract":
        bal = f["open_p"] == f["close_p"]
        return {"task_id": wf, "status": "valid" if bal else "invalid", "lang": f["lang"], "func": f["func"], "balanced": bal}
    if wf == "vin-door-sticker-ocr":
        vok = _check_vin(f["vin17"])
        return {"task_id": wf, "status": "valid" if vok else "invalid", "vin_ok": vok, "front_psi": f["front_psi"], "rear_psi": f["rear_psi"]}
    return {"task_id": wf, "status": "invalid", "error": "bad_shape"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=None)
    parser.add_argument("--output", default=None)
    args = parser.parse_args(argv)
    if args.input:
        raw = Path(args.input).read_text(encoding="utf-8")
    elif args.output:
        raw = Path(args.output).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        data = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(data) is not dict or not data:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(data), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
