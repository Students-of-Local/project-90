#!/usr/bin/env python3
# Development case generator for family s0144.
import argparse
import hashlib
import json

FAMILY = "s0144"
TASK_SAMPLE = 144

FIRST = ["Mara", "Tobias", "Priya", "Jonas", "Ingrid", "Kwame", "Lena", "Dmitri", "Amara", "Felix"]
LAST = ["Quillon", "Harrow", "Vance", "Okafor", "Lindqvist", "Marsh", "Teague", "Ruiz", "Brandt", "Nakamura"]
CARRIERS = ["Harbor Freight Lines", "Northwind Express", "Cedar Parcel Co", "Bluebird Logistics"]
CURR = ["USD", "EUR", "GBP", "CAD"]
CURR_CUE = {
    "USD": ["USD", "US dollars"],
    "EUR": ["EUR", "euros"],
    "GBP": ["GBP", "pounds sterling"],
    "CAD": ["CAD", "Canadian dollars"],
}
PAY_CUE = {
    "paid": ["payment captured", "paid"],
    "pending": ["payment pending", "awaiting payment"],
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_case(seed, n):
    k = h(seed, n, "k")
    first = pick(FIRST, seed, n, "f")
    last = pick(LAST, seed, n, "l")
    name = f"{first} {last}"
    email = f"{first.lower()}.{last.lower()}@example.org"
    order_no = f"ORD-{44000 + (h(seed, n, 'o') % 900)}"
    cur = CURR[k % len(CURR)]
    pay = "paid" if (k // 7) % 2 == 0 else "pending"
    total_cents = 1000 + (h(seed, n, 't') % 980000)
    total = round(total_cents / 100.0, 2)
    carrier = pick(CARRIERS, seed, n, "c")
    tracking = f"HF{7000000000 + (h(seed, n, 'tr') % 2000000000)}"
    ship_day = 1 + (h(seed, n, 'sd') % 27)
    ship_date = f"2026-03-{ship_day:02d}"
    transit = 2 + (h(seed, n, 'tt') % 6)
    subject = f"Your order {order_no} has shipped"
    body = ("Thank you for your purchase. Your payment was captured and "
            "your order is on its way.") if pay == "paid" else \
           ("Thank you for your order. Your payment is pending and "
            "we will ship once it clears.")
    total_str = f"{total:,.2f}" if (k % 2 == 0) else f"{total:.2f}"
    cue = CURR_CUE[cur][k % 2]
    pcue = PAY_CUE[pay][(k // 3) % 2]
    lines = [
        f"Order {order_no} for {name} ({email})",
        f"Charged total {total_str} {cue if cue in ('USD','EUR','GBP','CAD') else cur}",
        f"Status: {pcue}",
        f"Carrier {carrier}, tracking {tracking}, shipped {ship_date}, transit {transit} days",
        f"Subject: {subject}",
        f"Body: {body}",
    ]
    if (k // 5) % 2 == 0:
        text = "\n".join(lines)
    else:
        text = (f"Order record. {lines[0]}. {lines[1]}. {lines[2]}. "
                f"{lines[3]}. {lines[4]}. {lines[5]}.")
    facts = {
        "customer": {"name": name, "email": email},
        "order": {"number": order_no, "total": total, "currency": cur,
                  "payment_status": pay},
        "shipment": {"carrier": carrier, "tracking_number": tracking,
                     "ship_date": ship_date, "transit_days": transit},
        "email_subject": subject,
        "email_body": body,
    }
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for i in range(a.per_task):
        c = make_case(a.seed, i)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{i:02d}",
            "sample_no": TASK_SAMPLE,
            "input": c["input"],
            "facts": c["facts"],
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
