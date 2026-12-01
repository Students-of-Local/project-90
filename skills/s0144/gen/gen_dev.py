import argparse
import hashlib
import json

TASK_ID = "15709"
SAMPLE_NO = 144

CUSTOMERS = ["Alex Morgan", "Priya Natarajan", "Tomas Ferreira", "Mei Lin Zhou", "Kwame Asante", "Sofia Lindqvist", "Ravi Kulkarni", "Hannah O'Neill"]
CARRIERS = ["Northwind Express", "Blue Harbor Freight", "Quickline Parcel", "Summit Ground Post", "Redwood Logistics"]
SUBJECTS = [
    "Your order has shipped",
    "Good news: your order is on its way",
    "Shipment confirmation for your recent order",
    "Your package has left our warehouse",
]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, n):
    pick = lambda salt, options: options[h(seed, n, salt) % len(options)]
    order_num = 1000 + h(seed, n, "ord") % 8999
    order_id = f"ORD-{order_num}"
    customer = pick("cust", CUSTOMERS)
    cents = h(seed, n, "tot") % 99000 + 500
    total = round(cents / 100.0, 2)
    total_str = f"{total:,.2f}"
    month = h(seed, n, "mon") % 12 + 1
    day = h(seed, n, "day") % 28 + 1
    ship_date = f"2026-{month:02d}-{day:02d}"
    carrier = pick("car", CARRIERS)
    tracking = f"{carrier.split()[0][:2].upper()}{h(seed, n, 'trk') % 900000000 + 100000000}"
    subject = pick("subj", SUBJECTS)
    style = h(seed, n, "style") % 3
    if style == 0:
        text = (f"Order {order_id} for {customer} totals ${total_str}. "
                f"It shipped on {ship_date} via {carrier}, tracking number {tracking}.")
    elif style == 1:
        text = (f"Customer: {customer}. Order ID: {order_id}. Total: {total_str} USD. "
                f"Carrier: {carrier}. Ship date {ship_date}. Tracking {tracking}.")
    else:
        text = (f"We confirm the completed transaction {order_id} of {customer} at a total of "
                f"{total_str} dollars. Shipped {ship_date} with {carrier}; tracking {tracking}.")
    inp = f"Subject line: {subject}. {text}"
    facts = {
        "subject_text": subject,
        "order": {"id": order_id, "customer_name": customer, "total": total},
        "shipment": {"ship_date": ship_date, "carrier": carrier, "tracking_number": tracking},
    }
    return {"input": inp, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = make_row(a.seed, n)
        out = {
            "id": f"d-s{a.seed}-t{TASK_ID}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": row["input"],
            "facts": row["facts"],
        }
        print(json.dumps(out))


if __name__ == "__main__":
    main()
