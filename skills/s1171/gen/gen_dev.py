#!/usr/bin/env python3
# Development case generator for family s1171: compute balances, totals, or commissions.
import argparse
import hashlib
import json
import sys

FAMILY = "s1171"
SAMPLE_NO = 1171
TASK_ID = "9715"

NAMES = [
    "Harbor Supply Co", "Juniper Works LLC", "Maple Ridge Dental", "Copperline Traders",
    "Northgate Bakery", "Silverpine Studio", "Redfield Logistics", "Oakhollow Farms",
    "Blue Heron Textiles", "Ironbridge Parts", "Lantern Books", "Cedar Fork Market",
]

NUMS_INT = [100, 250, 480, 1200, 3150, 5000, 7425, 12000, 23400, 80500, 233000]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_money(x, commas):
    if isinstance(x, float) and x != int(x):
        s = f"{x:.2f}"
    else:
        s = str(int(x))
    if commas and len(s.split(".")[0].lstrip("-")) >= 4:
        whole, _, frac = s.partition(".")
        neg = whole.startswith("-")
        whole = whole.lstrip("-")
        whole = f"{int(whole):,}"
        s = ("-" if neg else "") + whole + ("." + frac if frac else "")
    return s


def build(seed, n):
    name = pick(NAMES, seed, n, "name")
    commas = h(seed, n, "c") % 2 == 0
    opening = [1200.5, 250, 3150, 80.75, 5000, 12000][h(seed, n, "o") % 6]
    n_tx = 2 + h(seed, n, "nt") % 4
    transactions = []
    for i in range(n_tx):
        kind = "credit" if h(seed, n, f"k{i}") % 2 == 0 else "debit"
        amt = [75, 125.25, 300, 480, 910.5, 1500, 64][h(seed, n, f"a{i}") % 7]
        transactions.append((kind, amt))
    rate = [2, 3.5, 4, 5, 7.5, 10][h(seed, n, "r") % 6]
    sales = [5000, 7425, 12000, 23400, 1800, 9650][h(seed, n, "s") % 6]

    balance = opening
    for kind, amt in transactions:
        balance += amt if kind == "credit" else -amt
    commission = sales * rate / 100.0

    facts = {
        "account_name": name,
        "opening_balance": float(opening),
        "transactions": [{"kind": k, "amount": float(a)} for k, a in transactions],
        "commission_rate_percent": float(rate),
        "sales_total": float(sales),
    }

    cue_pairs = {"credit": ["deposit", "credit"], "debit": ["withdrawal", "debit"]}
    style = h(seed, n, "style") % 3
    lines = []
    if style == 0:
        lines.append(f"Account holder: {name}")
        lines.append(f"Opening balance: ${fmt_money(opening, commas)}")
        lines.append("Ledger lines:")
        for kind, amt in transactions:
            cue = cue_pairs[kind][h(seed, n, 'cue' + kind) % 2]
            lines.append(f"  {cue} ${fmt_money(amt, commas)}")
        lines.append(f"Commission schedule: {rate}% on sales of ${fmt_money(sales, commas)}")
        text = "\n".join(lines)
    elif style == 1:
        parts = [f"Statement for {name}. The opening balance was ${fmt_money(opening, commas)}."]
        for kind, amt in transactions:
            cue = cue_pairs[kind][h(seed, n, 'cue' + kind) % 2]
            parts.append(f"A {cue} of ${fmt_money(amt, commas)} posted.")
        parts.append(f"Sales for the period totaled ${fmt_money(sales, commas)}, with a commission rate of {rate} percent.")
        text = " ".join(parts)
    else:
        text = (f"Packet: [1] Account {name}, opening {fmt_money(opening, commas)} dollars. "
                f"[2] Activity: " + "; ".join(
                    f"{cue_pairs[k][h(seed, n, 'cue' + k) % 2]} {fmt_money(a, commas)}" for k, a in transactions)
                + f". [3] Commission {rate}% on sales {fmt_money(sales, commas)}.")

    if h(seed, n, "lead") % 2 == 0 and not text.startswith(name):
        text = f"{name} -- " + text

    expected_facts = facts
    return {
        "id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": expected_facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = build(args.seed, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
