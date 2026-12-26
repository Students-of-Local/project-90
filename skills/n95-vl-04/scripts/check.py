#!/usr/bin/env python3
"""Clean-room independent verifier for n95-vl-04 (13 multimodal-vl workflows + unreadable refusal)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SCHEMAS: dict[str, dict[str, str]] = {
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

OUT_SCHEMAS: dict[str, dict[str, str]] = {
    "circuit-breaker-panel-ocr": {"slot": "int", "slot_ok": "bool", "amps_ok": "bool"},
    "grocery-receipt-unit-price": {"item": "str", "c_per_oz": "int", "ok": "bool"},
    "multimodal-shipping-scale-ocr": {"weight_oz": "int", "track_ok": "bool", "unit": "str"},
    "ops-vl-auction-catalog-lot-ocr": {"lot": "int", "bounds_ok": "bool", "mid_c": "int"},
    "ops-vl-electrical-meter-kwh-ocr": {"mod_usage": "int", "ok": "bool"},
    "ops-vl-handwritten-inventory-ocr": {"sku": "str", "delta": "int", "mismatch": "bool"},
    "ops-vl-pcb-silkscreen-ocr-bom": {"board": "str", "diff": "int", "complete": "bool"},
    "ops-vl-restaurant-split-check-ocr": {"total_c": "int", "share_c": "int", "rem_c": "int"},
    "ops-vl-ui-table-pagination-ocr": {"dedup_rows": "int", "ok": "bool"},
    "ops-vl-water-test-strip-color-ocr": {"ph_ok": "bool", "ppm_ok": "bool", "all_ok": "bool"},
    "org-diagram-to-csv": {"edge": "str", "acyclic_ok": "bool"},
    "screenshot-code-extract": {"lang": "str", "func": "str", "balanced": "bool"},
    "vin-door-sticker-ocr": {"vin_ok": "bool", "front_psi": "int", "rear_psi": "int"},
}

VIN_CHAR_VAL = {
    "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8,
    "J": 1, "K": 2, "L": 3, "M": 4, "N": 5, "P": 7, "R": 9,
    "S": 2, "T": 3, "U": 4, "V": 5, "W": 6, "X": 7, "Y": 8, "Z": 9,
}
VIN_POS_WT = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)


def _ok_type(v: Any, kind: str) -> bool:
    if kind == "int":
        return type(v) is int
    if kind == "bool":
        return type(v) is bool
    return type(v) is str and len(v.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in v)


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _iso_vin_valid(raw_vin: str) -> bool:
    up = raw_vin.upper()
    if len(up) != 17 or "I" in up or "O" in up or "Q" in up:
        return False
    s = 0
    for pos, ch in enumerate(up):
        if "0" <= ch <= "9":
            s += int(ch) * VIN_POS_WT[pos]
        elif ch in VIN_CHAR_VAL:
            s += VIN_CHAR_VAL[ch] * VIN_POS_WT[pos]
        else:
            return False
    return up[8] == ("X" if s % 11 == 10 else str(s % 11))


def _usd_to_cents(raw: str) -> int | None:
    txt = "".join(raw.split()).replace(",", "")
    if txt.startswith("$"):
        txt = txt[1:]
    if not txt:
        return None
    if "." in txt:
        segs = txt.split(".")
        if len(segs) != 2 or not all("0" <= c <= "9" for c in segs[0]) or not segs[0]:
            return None
        if not all("0" <= c <= "9" for c in segs[1]) or len(segs[1]) > 2 or not segs[1]:
            return None
        frac = int(segs[1]) * 10 if len(segs[1]) == 1 else int(segs[1])
        return int(segs[0]) * 100 + frac
    if not all("0" <= c <= "9" for c in txt):
        return None
    return int(txt) * 100


def _mod10_12(num: str) -> bool:
    if len(num) != 12 or not all("0" <= ch <= "9" for ch in num):
        return False
    total = sum(int(ch) * (3 if i % 2 == 0 else 1) for i, ch in enumerate(num[:11]))
    return (10 - (total % 10)) % 10 == int(num[11])


def check_runtime(case: Any, output: str) -> list[str]:
    del case
    txt = (output or "").strip()
    if not txt:
        return ['FIX: Empty output; return minified JSON {"workflow":"...","fields":{...}}.']
    try:
        obj = json.loads(txt)
    except Exception:
        return ["FIX: Malformed JSON; return valid minified JSON only."]
    if type(obj) is not dict:
        return ["FIX: Root value must be a JSON object."]
    if "task_id" in obj and "status" in obj:
        tid = obj.get("task_id")
        st = obj.get("status")
        if tid == "unreadable-image":
            if obj == {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}:
                return []
            return ['FIX: Unreadable refusal must be exact {"task_id":"unreadable-image","status":"needs_more_data","reason":"unreadable_image"}.']
        if type(tid) is not str or tid not in OUT_SCHEMAS:
            return ["FIX: Unknown task_id slug; copy an exact slug from SKILL.md."]
        if st not in ("valid", "invalid"):
            return ["FIX: Unrecognized status value."]
        if st == "invalid" and set(obj.keys()) == {"task_id", "status", "error"}:
            req_desc = ", ".join(f"{rk}:{rv}" for rk, rv in sorted(SCHEMAS[tid].items()))
            return [f"FIX: Invalid/incomplete extraction for {tid}. Emit exact keys [{req_desc}] (dollar fields as strings like '$12.50', integer fields as bare unquoted numbers)."]
        want_out = OUT_SCHEMAS[tid]
        exp_keys = {"task_id", "status"} | set(want_out.keys())
        if set(obj.keys()) != exp_keys:
            return [f"FIX: Output keys mismatch for {tid}; expected {sorted(exp_keys)}."]
        for k, kind in want_out.items():
            if not _ok_type(obj[k], kind):
                return [f"FIX: Output field {k!r} must be valid {kind} without control chars."]
        return []
    if set(obj.keys()) != {"workflow", "fields"}:
        return ["FIX: Root object must contain exactly keys 'workflow' and 'fields'."]
    slug = obj["workflow"]
    if type(slug) is not str or slug not in SCHEMAS:
        return ["FIX: Unknown workflow slug; copy an exact slug from SKILL.md."]
    vals = obj["fields"]
    if type(vals) is not dict:
        return ["FIX: 'fields' must be a JSON object."]
    if slug == "unreadable-image":
        return [] if not vals else ["FIX: unreadable-image must use empty fields {}."]
    want = SCHEMAS[slug]
    miss = sorted(set(want) - set(vals))
    extra = sorted(set(vals) - set(want))
    errs: list[str] = []
    if miss:
        errs.append(f"FIX: Missing fields {miss} for {slug}.")
    if extra:
        errs.append(f"FIX: Extra fields {extra} for {slug}.")
    for k, kind in want.items():
        if k in vals and not _ok_type(vals[k], kind):
            errs.append(
                f"FIX: Field {k!r} must be a bare unquoted integer (no quotes, no decimal)."
                if kind == "int"
                else f"FIX: Field {k!r} must be a non-empty string with no control characters."
            )
        elif k in vals and k in ("price", "tax", "total", "low", "high", "sub", "tip") and _usd_to_cents(vals[k]) is None:
            errs.append(f"FIX: Field {k!r} must be a valid dollar string like '$12.50' (digits and optional decimal).")
    return errs


def compute_out(doc: Any) -> dict[str, Any]:
    if type(doc) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    w = doc.get("workflow")
    d = doc.get("fields")
    if type(w) is not str or w not in SCHEMAS:
        return {"task_id": w if _ok_type(w, "str") else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(d) is not dict:
        return {"task_id": w, "status": "invalid", "error": "bad_shape"}
    if w == "unreadable-image":
        return {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"} if not d else {"task_id": w, "status": "invalid", "error": "bad_input"}
    req = SCHEMAS[w]
    if set(d.keys()) != set(req.keys()) or not all(_ok_type(d[k], kind) for k, kind in req.items()):
        return {"task_id": w, "status": "invalid", "error": "bad_input"}
    if w == "circuit-breaker-panel-ocr":
        s_ok = 1 <= d["slot"] <= 42
        a_ok = d["amps"] in (15, 20, 30, 40, 50, 60, 100) and d["poles"] in (1, 2)
        return {"task_id": w, "status": "valid" if (s_ok and a_ok) else "invalid", "slot": d["slot"], "slot_ok": s_ok, "amps_ok": a_ok}
    if w == "grocery-receipt-unit-price":
        pc, tc, totc = _usd_to_cents(d["price"]), _usd_to_cents(d["tax"]), _usd_to_cents(d["total"])
        if pc is None or tc is None or totc is None:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        unit = pc // max(1, d["oz"])
        good = (pc + tc) == totc
        return {"task_id": w, "status": "valid" if good else "invalid", "item": d["item"], "c_per_oz": unit, "ok": good}
    if w == "multimodal-shipping-scale-ocr":
        t_ok = _mod10_12(d["track12"])
        return {"task_id": w, "status": "valid" if t_ok else "invalid", "weight_oz": d["weight_oz"], "track_ok": t_ok, "unit": d["unit"].lower()}
    if w == "ops-vl-auction-catalog-lot-ocr":
        lc, hc = _usd_to_cents(d["low"]), _usd_to_cents(d["high"])
        if lc is None or hc is None:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        b_ok = d["lot"] > 0 and hc >= lc
        return {"task_id": w, "status": "valid" if b_ok else "invalid", "lot": d["lot"], "bounds_ok": b_ok, "mid_c": (lc + hc) // 2}
    if w == "ops-vl-electrical-meter-kwh-ocr":
        kwh = (d["curr_dial"] - d["prev_dial"]) % 100000
        good = kwh == d["usage"]
        return {"task_id": w, "status": "valid" if good else "invalid", "mod_usage": kwh, "ok": good}
    if w == "ops-vl-handwritten-inventory-ocr":
        gap = d["counted"] - d["expected"]
        return {"task_id": w, "status": "valid", "sku": d["sku"], "delta": gap, "mismatch": gap != 0}
    if w == "ops-vl-pcb-silkscreen-ocr-bom":
        gap = d["silk_cnt"] - d["bom_cnt"]
        return {"task_id": w, "status": "valid" if gap == 0 else "invalid", "board": d["board"], "diff": gap, "complete": gap == 0}
    if w == "ops-vl-restaurant-split-check-ocr":
        sc, tc, tipc = _usd_to_cents(d["sub"]), _usd_to_cents(d["tax"]), _usd_to_cents(d["tip"])
        if sc is None or tc is None or tipc is None:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        amt = sc + tc + tipc
        ppl = max(1, d["diners"])
        return {"task_id": w, "status": "valid", "total_c": amt, "share_c": amt // ppl, "rem_c": amt % ppl}
    if w == "ops-vl-ui-table-pagination-ocr":
        uniq = d["p1_rows"] + d["p2_rows"] - d["overlap"]
        good = uniq == d["footer"]
        return {"task_id": w, "status": "valid" if good else "invalid", "dedup_rows": uniq, "ok": good}
    if w == "ops-vl-water-test-strip-color-ocr":
        p_ok = 0 <= d["ph_x10"] <= 140
        m_ok = d["cl_ppm"] >= 0 and d["hard_ppm"] >= 0
        ok_all = p_ok and m_ok
        return {"task_id": w, "status": "valid" if ok_all else "invalid", "ph_ok": p_ok, "ppm_ok": m_ok, "all_ok": ok_all}
    if w == "org-diagram-to-csv":
        ok_a = d["parent"] != d["child"] and d["level"] >= 1
        return {"task_id": w, "status": "valid" if ok_a else "invalid", "edge": f"{d['parent']}->{d['child']}", "acyclic_ok": ok_a}
    if w == "screenshot-code-extract":
        ok_b = d["open_p"] == d["close_p"]
        return {"task_id": w, "status": "valid" if ok_b else "invalid", "lang": d["lang"], "func": d["func"], "balanced": ok_b}
    if w == "vin-door-sticker-ocr":
        v_ok = _iso_vin_valid(d["vin17"])
        return {"task_id": w, "status": "valid" if v_ok else "invalid", "vin_ok": v_ok, "front_psi": d["front_psi"], "rear_psi": d["rear_psi"]}
    return {"task_id": w, "status": "invalid", "error": "bad_shape"}


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    rt = check_runtime(case, output)
    if rt:
        return rt
    doc = json.loads(output.strip())
    got = compute_out(doc) if set(doc.keys()) == {"workflow", "fields"} else doc
    exp = case.get("expected")
    if not _same(got, exp):
        return ["FIX: Graded output does not match expected result."]
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case, out) if args.mode == "runtime" else check_grade(case, out)
    if errs:
        for e in errs:
            print(e)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
