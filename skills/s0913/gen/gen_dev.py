import argparse
import hashlib
import json
import sys

STORES = ["Harbor Lane Cafe", "Maple Street Diner", "Riverside Grill", "Oak Point Bakery", "Cedar Corner Kitchen", "North Gate Deli"]
TENDERS = {
    "cash": ["CASH", "Cash tender"],
    "card": ["CARD", "Credit", "Debit"],
    "gift_card": ["GIFT", "Gift card"],
    "refund": ["REFUND", "Refund"],
}


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seed, n, k, options):
    return options[h(seed, n, k) % len(options)]


def money(x):
    return f"{x:.2f}"


def fmt_amount(v, commas):
    if commas and v >= 1000:
        return f"{v:,.2f}"
    return f"{v:.2f}"


def build(seed, n):
    store = pick(seed, n, 1, STORES)
    month = 1 + h(seed, n, 2) % 12
    day = 1 + h(seed, n, 3) % 28
    date = f"2026-{month:02d}-{day:02d}"
    opening = float(50 + h(seed, n, 4) % 300)
    cash_amt = round(200 + (h(seed, n, 5) % 90000) / 100, 2)
    card_amt = round(100 + (h(seed, n, 6) % 120000) / 100, 2)
    gift_amt = round((h(seed, n, 7) % 9000) / 100, 2)
    refund_amt = round((h(seed, n, 8) % 4000) / 100, 2)
    lines = [("cash", cash_amt), ("card", card_amt)]
    if gift_amt > 0:
        lines.append(("gift_card", gift_amt))
    if refund_amt > 0:
        lines.append(("refund", refund_amt))
    expected_cash_sales = cash_amt - (refund_amt if False else 0)
    expected = opening + cash_amt
    delta_choice = h(seed, n, 9) % 5
    deltas = [0.0, 12.5, -7.25, 0.0, 3.0]
    counted_extra = deltas[delta_choice]
    counted = round(expected + counted_extra, 2)
    if counted < 0:
        counted = 0.0
    deposit = round(max(0.0, counted - opening), 2)
    commas = h(seed, n, 10) % 2 == 0
    layout = h(seed, n, 11) % 3
    cue_choice = h(seed, n, 12) % 2
    facts = {
        "store": store,
        "business_date": date,
        "opening_float": opening,
        "sales_lines": [{"tender": t, "amount": a} for t, a in lines],
        "counted_cash": counted,
        "deposit_amount": deposit,
    }
    rows = []
    for t, a in lines:
        cue = TENDERS[t][cue_choice % len(TENDERS[t])]
        rows.append(f"{cue} {fmt_amount(a, commas)}")
    if layout == 0:
        text = (
            f"REGISTER TAPE - {store}\n"
            f"Business date {date}\n"
            f"Opening float {fmt_amount(opening, commas)}\n"
            + "\n".join(rows) + "\n"
            f"Till count at close (excl. float): {fmt_amount(counted, commas)}\n"
            f"Deposit slip total {fmt_amount(deposit, commas)}"
        )
    elif layout == 1:
        text = (
            f"On {date} at {store} the drawer opened with {fmt_amount(opening, commas)} in cash. "
            + " Then ".join(rows) + ". "
            f"At close the till held {fmt_amount(counted, commas)} in cash, not counting the float, "
            f"and the deposit slip reads {fmt_amount(deposit, commas)}."
        )
    else:
        text = (
            f"Packet for {date}\n"
            f"Doc 1 (register tape): {store}\n"
            + "; ".join(rows) + "\n"
            f"Doc 2 (till count): {fmt_amount(counted, commas)} cash excluding float\n"
            f"Doc 3 (deposit): {fmt_amount(deposit, commas)} slip, opening float {fmt_amount(opening, commas)}"
        )
    return {"id": f"d-s{seed}-t913-{n:02d}", "sample_no": 913, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
