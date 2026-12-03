import argparse
import hashlib
import json
import sys

VENDORS = ["Harbor Supply Co", "Maple Casket Works", "Linden Floral Studio", "Cedar Hill Printing", "Riverside Linen Service", "Northgate Transport"]
CLIENTS = ["Reyes Family", "Okafor Household", "Lindqvist Family", "Tanaka Estate", "Moreau Family", "Brandt Household"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def money(v, commas):
    return f"{v:,}" if commas else str(v)


def make_row(seed, n):
    k = h(seed, n, "k")
    nv = 2 + k % 2
    vendors = []
    used = set()
    for i in range(nv):
        idx = h(seed, n, f"v{i}") % len(VENDORS)
        while idx in used:
            idx = (idx + 1) % len(VENDORS)
        used.add(idx)
        order = 500 + (h(seed, n, f"o{i}") % 40) * 100
        diff = (h(seed, n, f"d{i}") % 5) * 50 - 100
        inv = max(0, order + diff)
        vendors.append({"name": VENDORS[idx], "order_total": order, "invoiced_total": inv})
    cname = CLIENTS[h(seed, n, "c") % len(CLIENTS)]
    charges = 2000 + (h(seed, n, "ch") % 60) * 100
    payments = (h(seed, n, "p") % (charges // 100 + 1)) * 100
    commas = h(seed, n, "cm") % 2 == 0
    style = h(seed, n, "st") % 3
    lines = []
    if style == 0:
        lines.append("Funeral home ledger extract. Client account: " + cname + ".")
        for v in vendors:
            lines.append(f"PO total for {v['name']}: {money(v['order_total'], commas)} dollars.")
            lines.append(f"Invoices received from {v['name']} total {money(v['invoiced_total'], commas)} dollars.")
        lines.append(f"Service charges billed to {cname}: {money(charges, commas)} dollars.")
        lines.append(f"Payments received from {cname}: {money(payments, commas)} dollars.")
    elif style == 1:
        lines.append("Ledger register")
        lines.append("Vendor | PO amount | Invoice amount")
        for v in vendors:
            lines.append(f"{v['name']} | {money(v['order_total'], commas)} | {money(v['invoiced_total'], commas)}")
        lines.append(f"Client: {cname} | charges {money(charges, commas)} | payments {money(payments, commas)}")
    else:
        lines.append(f"Packet for the {cname} file. ")
        lines.append("Purchase orders and vendor invoices follow.")
        for v in vendors:
            lines.append(f"Vendor {v['name']}: order {money(v['order_total'], commas)}, invoiced {money(v['invoiced_total'], commas)}.")
        lines.append(f"Account summary: charged {money(charges, commas)}, received {money(payments, commas)}.")
    text = "\n".join(lines)
    facts = {
        "vendors": vendors,
        "client": {"name": cname, "charges": charges, "payments": payments},
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = make_row(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t938-{n:02d}",
            "sample_no": 938,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
