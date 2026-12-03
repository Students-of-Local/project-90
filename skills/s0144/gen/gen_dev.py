import argparse
import hashlib
import json
import sys

FAMILY = "s0144"
TASKS = [(144, "Deliver e-mail confirmation of completed transactions and shipment.")]

NAMES = ["Dana Whitfield", "Lucas Okafor", "Mei Tanaka", "Priya Raman", "Tomas Berg", "Helen Ruiz", "Samuel Adeyemi", "Ingrid Lowe"]
DOMAINS = ["mailbox.example", "post.example", "shop.example", "inbox.example"]
CARRIERS = ["Harbor Freight Post", "Northline Parcel", "Coastal Express", "Meridian Courier"]
STATUSES = [("completed", ["completed", "paid", "settled"]), ("pending", ["pending", "awaiting"]), ("failed", ["failed", "declined"])]
CURRENCIES = [("USD", ["USD", "$"]), ("EUR", ["EUR", "euro"]), ("GBP", ["GBP", "pound"])]


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_money(v, commas):
    if commas and v >= 1000:
        return f"{v:,.2f}"
    return f"{v:.2f}"


def make_case(seed, n):
    email_user = pick(NAMES, seed, n, "u").split()[0].lower()
    name = pick(NAMES, seed, n, "n")
    email = f"{email_user}{n % 97}@{pick(DOMAINS, seed, n, 'd')}"
    order_id = f"ORD-{10000 + (h(seed, n, 'o') % 89999)}"
    st_name, st_cues = STATUSES[h(seed, n, "s") % 3]
    cur, cur_cues = CURRENCIES[h(seed, n, "c") % 3]
    total = round(5 + (h(seed, n, "t") % 98000) / 100.0, 2)
    carrier = pick(CARRIERS, seed, n, "k")
    tracking = f"TRK{1000000 + (h(seed, n, 'tr') % 8999999)}"
    day = 1 + h(seed, n, "dd") % 28
    month = 1 + h(seed, n, "mm") % 12
    ship_date = f"2026-{month:02d}-{day:02d}"
    items = 1 + h(seed, n, "i") % 9
    commas = (h(seed, n, "cm") % 2 == 0)
    cue_status = st_cues[h(seed, n, "cs") % len(st_cues)]
    cue_cur = cur_cues[h(seed, n, "cc") % len(cur_cues)]
    money = fmt_money(total, commas)
    if cue_cur == "$":
        money_txt = f"$ {money}"
    else:
        money_txt = f"{money} {cue_cur}"
    if h(seed, n, "lead") % 2 == 0:
        head = f"Order record {order_id} for {name}."
    else:
        head = f"Merchant export: order {order_id}, customer {name}."
    text = (
        f"{head} Contact e-mail {email}. "
        f"Transaction status: {cue_status}. Total charged {money_txt}. "
        f"Shipment via {carrier}, tracking {tracking}, shipped {ship_date}, "
        f"{items} item{'s' if items != 1 else ''} shipped."
    )
    facts = {
        "order_id": order_id,
        "customer_name": name,
        "customer_email": email,
        "transaction_status": st_name,
        "transaction_total": total,
        "currency": cur,
        "shipment": {
            "carrier": carrier,
            "tracking_number": tracking,
            "ship_date": ship_date,
            "items_shipped": items,
        },
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    out = []
    for sample_no, _stmt in TASKS:
        for n in range(a.per_task):
            text, facts = make_case(a.seed, sample_no * 1000 + n)
            key = " ".join(text.lower().split())
            if key in seen:
                continue
            seen.add(key)
            row = {
                "id": f"d-s{a.seed}-t{sample_no}-{n:02d}",
                "sample_no": sample_no,
                "input": text,
                "facts": facts,
            }
            out.append(json.dumps(row, sort_keys=True))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
