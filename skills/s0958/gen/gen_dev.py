import argparse
import hashlib
import json

STORES = ["Harbor Supply Co", "Willow Market", "Cedar Goods", "North Avenue Hardware", "Pine & Post Outfitters", "Bluebird Trading"]
ITEMS = ["Lamp", "Bulb", "Rug", "Kettle", "Shelf Bracket", "Notebook", "Garden Hose", "Mug Set", "Work Gloves", "Cable Tie Pack"]
KINDS = {
    "purchase": ["purchase", "bought", "PO"],
    "sale": ["sale", "sold", "SALE"],
    "requisition": ["requisition", "req", "REQ"],
}
KIND_ORDER = ["purchase", "sale", "requisition"]


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def money(v, commas):
    whole = int(v)
    cents = int(round((v - whole) * 100))
    if cents == 100:
        whole += 1
        cents = 0
    s = f"{whole:,}" if commas else str(whole)
    if cents:
        s += f".{cents:02d}"
    return "$" + s


def make_entries(seed, n):
    count = 3 + h(seed, n, "cnt") % 4
    entries = []
    for i in range(count):
        kind = KIND_ORDER[(h(seed, n, f"k{i}") + i) % 3]
        item = ITEMS[h(seed, n, f"i{i}") % len(ITEMS)]
        qty = 1 + h(seed, n, f"q{i}") % 60
        cents_total = 500 + (h(seed, n, f"a{i}") % 400000)
        amount = round(cents_total / 100.0, 2)
        entries.append({"kind": kind, "item": item, "quantity": qty, "amount": amount})
    return entries


def render(store, entries, layout, commas, abbrev):
    lines = []
    if layout == 0:
        lines.append(f"Store log: {store}")
        lines.append("Type | Item | Qty | Amount")
        for e in entries:
            cue = KINDS[e["kind"]][1 if abbrev else 0]
            amt = money(e["amount"], commas)
            lines.append(f"{cue} | {e['item']} | {e['quantity']} | {amt}")
    elif layout == 1:
        lines.append(f"Daily note from {store}.")
        for e in entries:
            cue = KINDS[e["kind"]][0]
            amt = money(e["amount"], commas)
            lines.append(f"A {cue} of {e['quantity']} {e['item']} units totaling {amt} was recorded.")
    else:
        lines.append(f"Packet for {store}")
        lines.append("Document 1: ledger excerpt")
        for e in entries[:len(entries) // 2 + 1]:
            cue = KINDS[e["kind"]][2 if abbrev else 0]
            lines.append(f"- {cue}: {e['item']}, qty {e['quantity']}, value {money(e['amount'], commas)}")
        lines.append("Document 2: continued entries")
        for e in entries[len(entries) // 2 + 1:]:
            cue = KINDS[e["kind"]][0]
            lines.append(f"- {cue} recorded: {e['item']} x{e['quantity']} at {money(e['amount'], commas)}")
    return "\n".join(lines)


def build(seed, n):
    store = STORES[h(seed, n, "s") % len(STORES)]
    entries = make_entries(seed, n)
    layout = h(seed, n, "lay") % 3
    commas = (h(seed, n, "c") % 2) == 0
    abbrev = (h(seed, n, "ab") % 2) == 0
    text = render(store, entries, layout, commas, abbrev)
    facts = {"store": store, "entries": entries}
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    sample_no = 958
    for n in range(a.per_task):
        row = build(a.seed, n)
        out = {
            "id": f"d-s{a.seed}-t{sample_no}-{n:02d}",
            "sample_no": sample_no,
            "input": row["input"],
            "facts": row["facts"],
        }
        print(json.dumps(out))


if __name__ == "__main__":
    main()
