"""Grounding scan for NON-BLIND case files: which given (not computed) expected values are absent from the input.

Usage: python3 diag_ground.py FAMILY FILE [FILE...]
rate-metrics-b: given = numerator, denominator. Also reports distinct (metric, formula, unit) strings per file.
itemized-invoice: given = invoice_no, seller, customer, each line's description, quantity, unit_price; plus
"discount stated" and "tax stated" when the expected value is nonzero.
A number counts as present when any number written in the input equals it (commas and $ stripped).
"""
from __future__ import annotations

import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def numbers(text: str) -> set[Decimal]:
    out = set()
    for tok in NUM.findall(text):
        try:
            out.add(Decimal(tok.replace(",", "")).normalize())
        except InvalidOperation:
            pass
    return out


def has_num(value, nums: set[Decimal]) -> bool:
    return Decimal(str(value)).normalize() in nums


def scan(family: str, path: str) -> None:
    if any(part in str(Path(path).resolve()) for part in ("heldout", "research/frame/attempts")):
        raise SystemExit("refusing a held-out path")
    rows = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
    missing_rows, missing_vals, total_vals = 0, 0, 0
    strings = set()
    for row in rows:
        text = row["input"] if isinstance(row["input"], str) else json.dumps(row["input"], ensure_ascii=False)
        nums, e, miss = numbers(text), row["expected"], []
        if family == "rate-metrics-b":
            checks = [("numerator", has_num(e["numerator"], nums)), ("denominator", has_num(e["denominator"], nums))]
            strings.add((e["metric"], e["formula"], e["unit"]))
        else:
            checks = [(k, e[k] in text) for k in ("invoice_no", "seller", "customer")]
            for i, line in enumerate(e["lines"]):
                checks += [(f"lines[{i}].description", line["description"] in text),
                           (f"lines[{i}].quantity", has_num(line["quantity"], nums)),
                           (f"lines[{i}].unit_price", has_num(line["unit_price"], nums))]
            low = text.lower()
            if e["discount"]:
                checks.append(("discount stated", "discount" in low))
            if e["tax"]:
                checks.append(("tax stated", "tax" in low))
        miss = [k for k, ok in checks if not ok]
        total_vals += len(checks)
        missing_vals += len(miss)
        missing_rows += bool(miss)
    extra = f"; distinct (metric, formula, unit) strings: {len(strings)}" if strings else ""
    print(f"{path.rsplit('/', 1)[-1]}: rows with a given value absent from input {missing_rows}/{len(rows)}; "
          f"absent values {missing_vals}/{total_vals}{extra}")


if __name__ == "__main__":
    for p in sys.argv[2:]:
        scan(sys.argv[1], p)
