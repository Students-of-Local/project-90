import argparse
import hashlib
import json
import sys

FAMILY = "s0958"
TASK_SAMPLE = 958
TASK_ID = "662"

STORES = [
    "Harbor Supply Co", "Riverside Goods", "Maple Street Store", "North Pier Trading Co",
    "Cedar Hill Outfitters", "Lakeview Hardware", "Quarry Road Market", "Bayside Mercantile",
]
ITEMS = [
    "Copper fittings", "Pipe clamps", "Shop gloves", "Work lamps", "Garden hose",
    "Paint rollers", "Storage bins", "Cable ties", "Door hinges", "Mop heads",
    "Extension cords", "Rope coils", "Nail kegs", "Safety goggles", "Tool belts",
]
KINDS = ["purchase", "sale", "requisition"]
CUES = {
    "purchase": ["purchase", "bought", "PO"],
    "sale": ["sale", "sold", "receipt"],
    "requisition": ["requisition", "req", "internal request"],
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def money(v):
    # v is integer cents
    dollars, cents = divmod(v, 100)
    if cents == 0:
        return str(dollars)
    return f"{dollars}.{cents:02d}".rstrip("0").rstrip(".") if cents % 10 == 0 else f"{dollars}.{cents:02d}"


def fmt_amount(cents, commas):
    dollars, rem = divmod(cents, 100)
    body = f"{dollars:,}" if commas else str(dollars)
    if rem == 0:
        return body
    return f"{body}.{rem:02d}"


def build(seed, n):
    k = h(seed, n)
    store = STORES[k % len(STORES)]
    count = 3 + (k // 7) % 4
    entries = []
    for i in range(count):
        e = h(seed, n, f"e{i}")
        kind = KINDS[(e + i) % 3]
        item = ITEMS[e % len(ITEMS)]
        qty = 1 + (e // 11) % 60
        cents = 100 * (5 + (e // 97) % 2400) + (e // 13) % 100
        entries.append({"kind": kind, "item": item, "quantity": qty, "amount_cents": cents})
    # ensure each kind appears at least once for coverage
    for j, kind in enumerate(KINDS):
        if all(en["kind"] != kind for en in entries):
            entries[j] = dict(entries[j], kind=kind)
    commas = (k // 3) % 2 == 0
    cue_style = (k // 5) % 3
    layout = (k // 17) % 3

    lines = []
    def cue(kind):
        return CUES[kind][cue_style % len(CUES[kind])]

    facts_entries = []
    for en in entries:
        amt_text = fmt_amount(en["amount_cents"], commas)
        facts_entries.append({
            "kind": en["kind"],
            "item": en["item"],
            "quantity": en["quantity"],
            "amount": en["amount_cents"] / 100.0,
        })
        if layout == 0:
            lines.append(
                f"{cue(en['kind'])} | {en['item']} | qty {en['quantity']} | ${amt_text}"
            )
        elif layout == 1:
            lines.append(
                f"On the log, a {cue(en['kind'])} of {en['quantity']} {en['item']} came to ${amt_text}."
            )
        else:
            lines.append(
                f"- {en['item']}: {en['quantity']} units, {cue(en['kind'])}, total ${amt_text}"
            )

    if layout == 0:
        header = f"Store log for {store}"
        body = "\n".join(lines)
        text = f"{header}\n{body}\nPlease keep records of these purchases, sales, and requisitions."
    elif layout == 1:
        text = (f"Daily notes from {store}. " + " ".join(lines)
                + " Keep records of purchases, sales, and requisitions.")
    else:
        text = (f"Packet for {store}:\n" + "\n".join(lines)
                + "\nKeep records of purchases, sales, and requisitions from this log.")

    facts = {"store": store, "entries": facts_entries}
    return text, facts, facts_entries


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for n in range(args.per_task):
        text, facts, _ = build(args.seed, n)
        # convert amounts to clean JSON numbers
        for e in facts["entries"]:
            e["amount"] = round(e["amount"], 2)
        row = {
            "id": f"d-s{args.seed}-t{TASK_SAMPLE}-{n:02d}",
            "sample_no": TASK_SAMPLE,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
