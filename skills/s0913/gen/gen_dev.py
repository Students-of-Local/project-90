#!/usr/bin/env python3
"""Development case generator for family s0913.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
No network, no files, no third-party packages. Deterministic per seed.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 913
TASK_TAG = "t913"

OUTLETS = [
    "Harbor Grill", "Maple Street Diner", "Riverside Cafe", "Oak & Ember",
    "Northgate Kitchen", "Blue Heron Bistro", "Copper Fork", "Willow Lane Eatery",
    "Summit Taproom", "Cedar Table", "Lantern Noodle House", "Pier 9 Seafood",
]

LAYOUTS = ["register", "prose", "packet"]

CARD_CUES = ["card", "credit card", "card settlement", "debit card"]
OTHER_CUES = ["gift card", "voucher", "gift certificate"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def money(x, commas):
    cents = int(round(x * 100))
    dollars, c = divmod(cents, 100)
    if commas and dollars >= 1000:
        s = f"{dollars:,}"
    else:
        s = str(dollars)
    return f"{s}.{c:02d}"


def make_case(seed, n):
    outlet = pick(OUTLETS, seed, n, "outlet")
    year = 2025 + h(seed, n, "y") % 2
    month = 1 + h(seed, n, "m") % 12
    day = 1 + h(seed, n, "d") % 28
    date = f"{year:04d}-{month:02d}-{day:02d}"

    sales = round(300 + (h(seed, n, "s") % 180000) / 100.0, 2)
    other = round((h(seed, n, "o") % 9000) / 100.0, 2)
    card = round((h(seed, n, "c") % (int(sales * 100) - int(other * 100) + 1)) / 100.0, 2) if sales > other else 0.0
    card = min(card, round(sales - other, 2))
    if card < 0:
        card = 0.0
    float_amt = float(pick([100.0, 150.0, 200.0, 250.0, 300.0], seed, n, "f"))
    tol = float(pick([2.0, 3.0, 5.0, 10.0], seed, n, "t"))
    cash_expected = round(sales - card - other, 2)
    # Choose a variance in cents, sometimes exactly within tolerance, sometimes over, sometimes short
    mode = h(seed, n, "mode") % 4
    if mode == 0:
        var = 0.0
    elif mode == 1:
        var = round(tol * 0.6, 2)
    elif mode == 2:
        var = round(tol + 1.25 + (h(seed, n, "v") % 800) / 100.0, 2)
    else:
        var = -round(tol + 0.75 + (h(seed, n, "v") % 800) / 100.0, 2)
    cash_counted = round(cash_expected + float_amt + var, 2)
    if cash_counted < float_amt:
        cash_counted = round(float_amt + 0.5, 2)
        var = round(cash_counted - float_amt - cash_expected, 2)

    facts = {
        "outlet": outlet,
        "business_date": date,
        "sales_total": round(sales, 2),
        "cash_counted": round(cash_counted, 2),
        "card_settled": round(card, 2),
        "other_tender": round(other, 2),
        "cash_float": round(float_amt, 2),
        "tolerance": round(tol, 2),
    }

    layout = pick(LAYOUTS, seed, n, "layout")
    commas = (h(seed, n, "comma") % 2) == 0
    first = (h(seed, n, "first") % 2) == 0
    card_word = pick(CARD_CUES, seed, n, "cw")
    other_word = pick(OTHER_CUES, seed, n, "ow")

    s_sales = money(sales, commas)
    s_cash = money(cash_counted, commas)
    s_card = money(card, commas)
    s_other = money(other, commas)
    s_float = money(float_amt, commas)
    s_tol = money(tol, commas)

    if layout == "register":
        lines = [
            f"REGISTER TAPE - {outlet}" if first else f"Z-report close for {outlet}",
            f"Business date: {date}",
            f"Gross sales (tax incl): ${s_sales}",
            f"{card_word.title()} tender: ${s_card}",
            f"{other_word.title()} tender: ${s_other}",
            f"Opening float: ${s_float}",
            f"Cash counted at close (incl float): ${s_cash}",
            f"Allowed variance: ${s_tol}",
        ]
        text = "\n".join(lines)
    elif layout == "prose":
        text = (
            f"At close on {date} the {outlet} register showed gross sales of ${s_sales} tax included. "
            f"The settlement report lists {card_word} tender of ${s_card} and {other_word} tender of ${s_other}. "
            f"The drawer started with a float of ${s_float} and the cash count, float included, came to ${s_cash}. "
            f"Our over/short tolerance is ${s_tol}."
        )
    else:
        text = (
            f"Packet for {outlet}, {date}.\n"
            f"Doc A (register tape): gross sales ${s_sales} (tax incl).\n"
            f"Doc B (settlement): {card_word} ${s_card}; {other_word} ${s_other}.\n"
            f"Doc C (cash count sheet): opening float ${s_float}; counted cash incl float ${s_cash}.\n"
            f"Doc D (policy): variance tolerance ${s_tol}."
        )

    return text, facts


def generate(seed, per_task):
    rows = []
    seen = set()
    n = 0
    while len(rows) < per_task:
        text, facts = make_case(seed, n)
        key = " ".join(text.lower().split())
        if key not in seen:
            seen.add(key)
            rows.append({
                "id": f"d-s{seed}-{TASK_TAG}-{len(rows):02d}",
                "sample_no": SAMPLE_NO,
                "input": text,
                "facts": facts,
            })
        n += 1
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
