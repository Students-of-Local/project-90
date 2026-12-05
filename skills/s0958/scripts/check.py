#!/usr/bin/env python3
"""Two-layer checker for s0958 (retail purchases, sales, requisitions record book)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TYPES = ("purchase", "sale", "requisition", "void")
FLAGS = ("ok", "reorder", "short")
TOP = ("store", "entries", "purchases_total", "sales_total", "requisitions_total", "void_count", "closing_stock")
ENTRY_KEYS = ("doc_no", "counterparty", "record_type", "amount")
STOCK_KEYS = ("sku", "closing_on_hand", "stock_flag")
TOL = 0.0049


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _parse(output: str) -> tuple[Any, str | None]:
    text = (output or "").strip()
    if not text:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with exactly one JSON object and no other text."


def _shape(obj: Any, src: str) -> list[str]:
    fx: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    if set(obj.keys()) != set(TOP):
        fx.append("FIX: Top-level keys must be exactly: " + ", ".join(TOP) + ".")
        return fx
    if not isinstance(obj["store"], str):
        fx.append("FIX: store must be a string.")
    elif src and obj["store"] not in src:
        fx.append("FIX: store must be copied exactly from the sheet heading.")
    for k in ("purchases_total", "sales_total", "requisitions_total"):
        if not _isnum(obj[k]):
            fx.append("FIX: " + k + " must be a number.")
        elif obj[k] < 0:
            fx.append("FIX: " + k + " cannot be negative.")
    if not _isint(obj["void_count"]):
        fx.append("FIX: void_count must be a whole number.")
    if not isinstance(obj["entries"], list) or not obj["entries"]:
        fx.append("FIX: entries must be a non-empty list, one record per document line.")
        return fx
    if not isinstance(obj["closing_stock"], list) or not obj["closing_stock"]:
        fx.append("FIX: closing_stock must be a non-empty list, one row per sku.")
        return fx
    sums = {"purchase": 0.0, "sale": 0.0, "requisition": 0.0}
    voids = 0
    bad = False
    for i, e in enumerate(obj["entries"]):
        tag = "entries[" + str(i) + "]"
        if not isinstance(e, dict) or set(e.keys()) != set(ENTRY_KEYS):
            fx.append("FIX: " + tag + " keys must be exactly doc_no, counterparty, record_type, amount.")
            bad = True
            continue
        for k in ("doc_no", "counterparty"):
            if not isinstance(e[k], str):
                fx.append("FIX: " + tag + "." + k + " must be a string.")
                bad = True
            elif src and e[k] not in src:
                fx.append("FIX: " + tag + "." + k + " must be copied exactly from the sheet: " + e[k])
        if e["record_type"] not in TYPES:
            fx.append("FIX: " + tag + ".record_type must be one of purchase, sale, requisition, void.")
            bad = True
        if not _isnum(e["amount"]):
            fx.append("FIX: " + tag + ".amount must be a number.")
            bad = True
            continue
        if e["amount"] < 0 or abs(round(e["amount"], 2) - e["amount"]) > 1e-9:
            fx.append("FIX: " + tag + ".amount must be 0 or more with at most 2 decimals.")
        if e["record_type"] == "void":
            voids += 1
            if e["amount"] != 0:
                fx.append("FIX: " + tag + " is void, so its amount must be 0.")
        elif e["record_type"] in sums:
            sums[e["record_type"]] += e["amount"]
    for i, r in enumerate(obj["closing_stock"]):
        tag = "closing_stock[" + str(i) + "]"
        if not isinstance(r, dict) or set(r.keys()) != set(STOCK_KEYS):
            fx.append("FIX: " + tag + " keys must be exactly sku, closing_on_hand, stock_flag.")
            bad = True
            continue
        if not isinstance(r["sku"], str):
            fx.append("FIX: " + tag + ".sku must be a string.")
        elif src and r["sku"] not in src:
            fx.append("FIX: " + tag + ".sku must be copied exactly from the stock list.")
        if not _isint(r["closing_on_hand"]):
            fx.append("FIX: " + tag + ".closing_on_hand must be a whole number.")
            bad = True
            continue
        if r["stock_flag"] not in FLAGS:
            fx.append("FIX: " + tag + ".stock_flag must be ok, reorder or short.")
    if bad:
        return fx
    pairs = (("purchases_total", "purchase"), ("sales_total", "sale"), ("requisitions_total", "requisition"))
    for key, typ in pairs:
        if _isnum(obj[key]) and abs(obj[key] - sums[typ]) > TOL:
            fx.append("FIX: " + key + " must equal the sum of the " + typ + " entry amounts (" + format(sums[typ], ".2f") + ").")
    if _isint(obj["void_count"]) and int(obj["void_count"]) != voids:
        fx.append("FIX: void_count must equal the number of void entries (" + str(voids) + ").")
    for r in obj["closing_stock"]:
        if isinstance(r.get("stock_flag"), str) and _isint(r.get("closing_on_hand")):
            c = r["closing_on_hand"]
            if c < 0 and r["stock_flag"] != "short":
                fx.append("FIX: closing below 0 must have stock_flag short (" + str(r.get("sku")) + ").")
            if c >= 0 and r["stock_flag"] == "short":
                fx.append("FIX: short is only for closing below 0 (" + str(r.get("sku")) + ").")
    return fx


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    src = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    return _shape(obj, src)


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: " + path + " should be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            out.append("FAIL: " + path + " has wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, out)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            out.append("FAIL: " + path + " should be a list.")
            return
        if len(exp) != len(got):
            out.append("FAIL: " + path + " has " + str(len(got)) + " items, expected " + str(len(exp)) + ".")
            return
        for i in range(len(exp)):
            _cmp(exp[i], got[i], path + "[" + str(i) + "]", out)
    elif isinstance(exp, bool):
        if got is not exp:
            out.append("FAIL: " + path + " differs.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: " + path + " expected " + repr(exp) + ".")
    elif isinstance(exp, int):
        if not _isint(got) or int(got) != exp:
            out.append("FAIL: " + path + " expected " + str(exp) + ".")
    elif isinstance(exp, float):
        if not _isnum(got) or abs(got - exp) > TOL:
            out.append("FAIL: " + path + " expected " + str(exp) + ".")
    else:
        if got != exp:
            out.append("FAIL: " + path + " differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    obj, err = _parse(output)
    if err:
        return errors or [err]
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    _cmp(expected, obj, "answer", errors)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
