#!/usr/bin/env python3
"""Dev case generator for itemized-invoice. Standard library only, deterministic."""
from __future__ import annotations

import argparse
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP

FAMILY_TASKS = [753, 1243]

SELLERS = ["Northwind Studio", "Harbor Labs", "Pine & Co. Consulting", "Ridgeline Works", "Bluebird Repairs", "Cedar Print House"]
CUSTOMERS = ["Alder Foods", "Kestrel Dental", "Mapleview School", "Orchard Lane LLC", "Quill Architects", "Summit Clinic"]
ITEMS = [
    "Consulting hours", "Site inspection", "Printed brochures", "Monthly maintenance",
    "Replacement filter", "Design revision", "Training session", "Data migration",
    "Shipping labels", "Support retainer", "Lab analysis", "Installation fee",
]


def _h(seed: int, n: int) -> int:
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def _pick(seq, seed: int, n: int, salt: int):
    return seq[(_h(seed, n * 31 + salt)) % len(seq)]


def _rng_int(seed: int, n: int, salt: int, lo: int, hi: int) -> int:
    return lo + (_h(seed, n * 37 + salt) % (hi - lo + 1))


def _q2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _num(x: Decimal):
    v = _q2(x)
    return float(v)


def build_case(seed: int, task_sample: int, n: int) -> dict:
    nlines = _rng_int(seed, n, 1, 1, 6)
    lines_in = []
    lines_out = []
    subtotal = Decimal(0)
    for i in range(nlines):
        desc = _pick(ITEMS, seed, n, 10 + i)
        qty_raw = _rng_int(seed, n, 20 + i, 1, 40)
        qty = Decimal(qty_raw) if _h(seed, n + i) % 3 else Decimal(qty_raw) / Decimal(4)
        price_cents = _rng_int(seed, n, 30 + i, 199, 25000)
        price = Decimal(price_cents) / Decimal(100)
        lt = _q2(qty * price)
        subtotal += lt
        lines_in.append({"description": desc, "quantity": float(qty), "unit_price": float(price)})
        lines_out.append({"description": desc, "quantity": float(qty), "unit_price": float(price), "line_total": _num(lt)})
    subtotal = _q2(subtotal)

    discount_pct = _rng_int(seed, n, 50, 0, 3) * 5  # 0,5,10,15 percent
    discount = _q2(subtotal * Decimal(discount_pct) / Decimal(100))
    tax_rate = [0, 5, 7, 8, 10, 20][_rng_int(seed, n, 51, 0, 5)]
    taxable = subtotal - discount
    tax = _q2(taxable * Decimal(tax_rate) / Decimal(100))
    amount_due = _q2(taxable + tax)

    seller = _pick(SELLERS, seed, n, 60)
    customer = _pick(CUSTOMERS, seed, n, 61)
    invoice_no = f"INV-{seed}{task_sample:04d}-{n:02d}"

    prompt_lines = "; ".join(
        f"{l['description']} x{l['quantity']:g} at {l['unit_price']:.2f}" for l in lines_in
    )
    extras = []
    if discount_pct:
        extras.append(f"{discount_pct}% discount")
    if tax_rate:
        extras.append(f"{tax_rate}% tax")
    extra_txt = (", " + ", ".join(extras)) if extras else ""
    text = (
        f"Seller: {seller}. Customer: {customer}. Invoice no: {invoice_no}. "
        f"Items: {prompt_lines}{extra_txt}."
    )

    expected = {
        "invoice_no": invoice_no,
        "seller": seller,
        "customer": customer,
        "lines": lines_out,
        "subtotal": _num(subtotal),
        "discount": _num(discount),
        "tax": _num(tax),
        "amount_due": _num(amount_due),
    }
    return {
        "id": f"d-s{seed}-t{task_sample}-{n:02d}",
        "sample_no": task_sample,
        "input": text,
        "expected": expected,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for task in FAMILY_TASKS:
        n = 0
        while n < args.per_task:
            case = build_case(args.seed, task, n)
            key = " ".join(str(case["input"]).lower().split())
            if key in seen:
                n += 1
                continue
            seen.add(key)
            row = {"id": case["id"], "sample_no": case["sample_no"], "input": case["input"], "expected": case["expected"]}
            print(json.dumps(row, ensure_ascii=False))
            n += 1


if __name__ == "__main__":
    main()
