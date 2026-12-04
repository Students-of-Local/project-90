import argparse
import hashlib
import json
import sys

PROPERTIES = ["Harbor Inn", "Cedar Lodge", "Maple Suites", "Riverside Motel", "Summit House", "Lakeview Hotel", "Pine Court", "Bayside Retreat", "Old Mill Inn", "Westgate Lodge"]
GUEST_NAMES = ["R. Okafor", "L. Brandt", "M. Qureshi", "T. Lindqvist", "S. Adeyemi", "J. Park", "A. Moreau", "D. Kowalski"]
VENDORS = ["linen service", "cleaning supplies", "utilities", "repairs", "food supplies", "laundry chemicals", "landscaping", "pool maintenance"]
MONTHS = ["March", "April", "May", "June", "July", "August", "September", "October"]


def h(seed, n, k=""):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def money(v, comma):
    if comma and v >= 1000:
        return f"${v:,.2f}"
    return f"${v:.2f}"


def build(seed, n, sample_no):
    k = h(seed, n)
    prop = PROPERTIES[k % len(PROPERTIES)]
    guest = GUEST_NAMES[(k >> 3) % len(GUEST_NAMES)]
    comma = (k >> 5) % 2 == 0
    layout = (k >> 7) % 3
    n_pay = 2 + (k >> 9) % 4
    n_exp = 2 + (k >> 11) % 4
    payments = []
    for i in range(n_pay):
        v = round(50 + (h(seed, n, f"p{i}") % 90000) / 100, 2)
        payments.append(v)
    expenditures = []
    for i in range(n_exp):
        v = round(20 + (h(seed, n, f"e{i}") % 60000) / 100, 2)
        expenditures.append(v)
    month = MONTHS[(k >> 13) % len(MONTHS)]
    abbrev = (k >> 15) % 2 == 0
    lead = (k >> 17) % 2 == 0

    pay_lines = []
    for i, v in enumerate(payments):
        pay_lines.append(f"guest folio {i+1}: {money(v, comma)} collected")
    exp_lines = []
    for i, v in enumerate(expenditures):
        vend = VENDORS[(k + i) % len(VENDORS)]
        exp_lines.append(f"{vend} invoice {i+1}: {money(v, comma)} paid")

    if layout == 0:
        body = (f"Ledger register, {month} ({'YTD' if abbrev else 'year to date'}).\n"
                f"Property: {prop}\nGuest {guest} rows:\n" + "\n".join("  " + l for l in pay_lines) +
                "\nVendor expenditure rows:\n" + "\n".join("  " + l for l in exp_lines))
    elif layout == 1:
        body = (f"At {prop} during {month}, the front desk recorded {len(payments)} guest payments "
                f"including one from {guest}: " + "; ".join(pay_lines) + ". "
                f"Operations paid {len(expenditures)} vendor bills: " + "; ".join(exp_lines) + ".")
    else:
        body = (f"Packet for {prop}.\nDoc A (cashier): " + "; ".join(pay_lines) +
                f".\nDoc B (accounts payable, {month}): " + "; ".join(exp_lines) +
                f".\nCustomer on file: {guest}.")

    if lead:
        text = f"{prop} ledger excerpt. " + body
    else:
        text = body
    text = text.replace("\n", "\n")

    facts = {
        "property": prop,
        "payments": [{"amount": v} for v in payments],
        "expenditures": [{"amount": v} for v in expenditures],
    }
    return {
        "id": f"d-s{seed}-t{sample_no}-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = build(a.seed, n, 86)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
