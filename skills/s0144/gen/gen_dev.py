#!/usr/bin/env python3
"""Development case generator for family s0144.

Prints one JSON object per line: {"id", "sample_no", "input", "expected"}.
Deterministic per seed; no randomness module used.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NOS = [144]

FIRST = ["Alice", "Brian", "Chloe", "Dmitri", "Elena", "Farid", "Grace", "Hiroshi",
         "Ines", "Jonas", "Kofi", "Lena", "Mateo", "Nadia", "Oscar", "Priya"]
LAST = ["Marlow", "Okafor", "Brandt", "Ferreira", "Lindqvist", "Tanaka", "Quinn",
        "Reyes", "Halvorsen", "Mensah", "Duarte", "Keller"]
ITEMS = ["Ceramic mug", "Canvas tote bag", "Wireless keyboard", "Trail running socks",
         "Stainless water bottle", "Desk lamp", "Notebook set", "Phone stand",
         "Herbal tea sampler", "Yoga mat"]
CARRIERS = ["UPS", "FedEx", "DHL Express", "USPS", "Royal Mail", "Canada Post"]
DOMAINS = ["example-mail.test", "shop-demo.test", "mail-sample.test", "inbox-demo.test"]


def _h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def _pick(seed, n, salt, seq):
    return seq[_h(seed, n, salt) % len(seq)]


def _build(seed, n, sample_no):
    first = _pick(seed, n, "first", FIRST)
    last = _pick(seed, n, "last", LAST)
    name = f"{first} {last}"
    local = f"{first.lower()}.{last.lower()}{n % 10}"
    domain = _pick(seed, n, "dom", DOMAINS)
    email = f"{local}@{domain}"
    order_id = f"ORD-{(_h(seed, n, 'oid') % 900000) + 100000}"
    count = (_h(seed, n, "cnt") % 3) + 1
    lines = []
    total_cents = 0
    for i in range(count):
        item = _pick(seed, n, f"item{i}", ITEMS)
        qty = (_h(seed, n, f"qty{i}") % 3) + 1
        price = ((_h(seed, n, f"price{i}") % 9000) + 500)
        total_cents += price * qty
        lines.append({"item": item, "qty": qty, "unit_cents": price})
    carrier = _pick(seed, n, "carrier", CARRIERS)
    tracking = f"{carrier[:2].upper()}{(_h(seed, n, 'trk') % 10**10):010d}"
    total = f"{total_cents // 100}.{total_cents % 100:02d}"
    item_names = ", ".join(l["item"] for l in lines)

    record = {
        "order_id": order_id,
        "customer_name": name,
        "customer_email": email,
        "items": lines,
        "total": total,
        "currency": "USD",
        "carrier": carrier,
        "tracking_number": tracking,
        "status": "completed",
        "shipped": True,
    }
    subject = f"Your order {order_id} has shipped"
    body = (
        f"Hello {first},\n\n"
        f"Thank you for your order {order_id}. Your payment of ${total} USD "
        f"has been received and the transaction is complete.\n\n"
        f"Items: {item_names}.\n\n"
        f"Your order has shipped via {carrier}. Tracking number: {tracking}.\n\n"
        f"Thank you for shopping with us."
    )
    expected = {"to": email, "subject": subject, "body": body}
    return {
        "id": f"d-s{seed}-t{sample_no}-{n:02d}",
        "sample_no": sample_no,
        "input": record,
        "expected": expected,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for sample_no in SAMPLE_NOS:
        for n in range(args.per_task):
            row = _build(args.seed, n, sample_no)
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
