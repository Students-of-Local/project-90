#!/usr/bin/env python3
"""Development case generator for family s1319 (repair bill / shop records)."""
import argparse
import hashlib
import json
import sys

FAMILY_ID = "s1319"
SAMPLE_NO = 1319

CUSTOMERS = ["Harbor Supply Co", "Northgate Dental", "Pine Ridge Schools", "Lakeview Clinic",
             "Bluewater Logistics", "Ferncliff Realty", "Oakmont Printing", "Sunrise Credit Union"]
PARTS = ["Toner drum", "Power supply unit", "Fuser assembly", "Card reader head", "Keypad membrane",
         "Cash cassette", "Hard drive 500GB", "Ribbon cartridge", "Network card", "Display cable"]
EXPENSE_LABELS = ["Courier fee", "Parking", "Shop supplies", "Travel mileage", "Lock replacement"]
STATUS_CUES = {
    "billable": ["billable", "customer pays"],
    "warranty": ["warranty", "under warranty"],
    "disputed": ["disputed", "under dispute"],
}
STATUSES = ["billable", "warranty", "disputed"]


def h(seed, n, tag=""):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def money(x):
    return f"${x:,.2f}"


def build(seed, n):
    r = lambda tag, k: h(seed, n, tag) % k
    rec_no = 40000 + r("rec", 9000)
    record_id = f"RO-{rec_no}"
    customer = CUSTOMERS[r("cust", len(CUSTOMERS))]
    status = STATUSES[r("status", 3)]
    cue_list = STATUS_CUES[status]
    cue = cue_list[r("cuepick", len(cue_list))]
    rate = float(60 + r("rate", 6) * 5)
    minutes_parts = [15 * (1 + r(f"tc{i}", 8)) for i in range(1 + r("ntc", 3))]
    labor_minutes = sum(minutes_parts)
    n_parts = 1 + r("nparts", 3)
    parts = []
    for i in range(n_parts):
        parts.append({
            "name": PARTS[r(f"pn{i}", len(PARTS))],
            "unit_price": float(5 + r(f"pp{i}", 60) * 2) + 0.5 * r(f"pc{i}", 2),
            "quantity": 1 + r(f"pq{i}", 3),
        })
    expenses = [float(3 + r(f"ex{i}", 40)) for i in range(r("nexp", 3))]
    tax_rate = float(5 + r("tax", 6) * 1.5)
    facts = {
        "record_id": record_id,
        "customer": customer,
        "status_cue": status,
        "labor_rate": rate,
        "labor_minutes": labor_minutes,
        "parts": parts,
        "expenses": expenses,
        "tax_rate_percent": tax_rate,
    }

    labor_lines = "; ".join(f"tech entry {m} min" for m in minutes_parts)
    part_lines = [f"{p['name']} unit {money(p['unit_price'])} qty {p['quantity']}" for p in parts]
    exp_lines = [f"{EXPENSE_LABELS[i % len(EXPENSE_LABELS)]} {money(e)}" for i, e in enumerate(expenses)]
    style = h(seed, n, "style") % 3
    if style == 0:
        text = (f"Repair order {record_id} for {customer}. Status: {cue}. "
                f"Labor rate ${rate:.2f}/hr. Time card: {labor_lines} (total {labor_minutes} min). "
                f"Parts: {'; '.join(part_lines)}. "
                f"Expenses: {', '.join(exp_lines) if exp_lines else 'none'}. "
                f"Sales tax {tax_rate:g}%.")
    elif style == 1:
        text = (f"SHOP PACKET\nRO no. {record_id} | Customer {customer}\n"
                f"Disposition: {cue}\nLabor @ ${rate:.2f} per hour\n"
                f"Time card minutes: {', '.join(str(m) for m in minutes_parts)} (sum {labor_minutes})\n"
                f"Parts list:\n" + "\n".join("  - " + x for x in part_lines) + "\n"
                f"Expense receipts:\n" + ("\n".join("  - " + x for x in exp_lines) if exp_lines else "  - none") + "\n"
                f"Tax rate: {tax_rate:g} percent")
    else:
        text = (f"Packet of {record_id}. Customer: {customer}. Record marked {cue}.\n"
                f"Technician logged {labor_minutes} minutes total at ${rate:.2f} an hour.\n"
                f"Parts used were " + ", ".join(part_lines) + ".\n"
                f"Other costs: " + (", ".join(exp_lines) if exp_lines else "none") + ".\n"
                f"Apply a {tax_rate:g}% tax.")
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO,
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, n)) + "\n")


if __name__ == "__main__":
    main()
