import argparse
import hashlib
import json
import sys

TASK_ID = "3347"
NAMES = [
    "Delacroix Family", "Harlow Household", "Brennan Estate", "Okafor Family",
    "Lindqvist Household", "Marchetti Family", "Tanaka Estate", "Whitfield Family",
    "Ruiz Household", "Kowalczyk Family",
]
ITEMS = [
    ("Oak Casket Model 7", 1200), ("Cloth-Covered Casket", 640),
    ("Bronze Urn", 95), ("Pine Casket Basic", 480), ("Ceramic Urn Blue", 130),
    ("Memorial Register Book", 55),
]
CHARGE_CUES = ["charge", "billed", "cash advance"]
PAY_CUES = ["payment received", "paid by", "deposit received"]
CREDIT_CUES = ["credit", "discount", "write-off"]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seed, n, k, options):
    return options[h(seed, n, k) % len(options)]


def money(v, comma):
    return f"${v:,}" if comma else f"${v}"


def build(seed, n):
    name = pick(seed, n, 0, NAMES)
    kind = h(seed, n, 1) % 3
    entries = []
    n_entries = 3 + h(seed, n, 2) % 4
    types = ["charge", "charge", "payment", "credit"]
    for i in range(n_entries):
        t = types[(h(seed, n, 10 + i)) % len(types)]
        if i == 0:
            t = "charge"
        amt = 50 + h(seed, n, 20 + i) % 2500
        ref_prefix = {"charge": "SV", "payment": "PM", "credit": "CR"}[t]
        ref = f"{ref_prefix}-{100 + i * 7 + h(seed, n, 30 + i) % 5}"
        entries.append({"entry_ref": ref, "entry_type": t, "amount": amt})
    inv = []
    n_items = 2 + h(seed, n, 3) % 3
    for j in range(n_items):
        iname, cost = ITEMS[(h(seed, n, 40 + j)) % len(ITEMS)]
        par = 3 + h(seed, n, 50 + j) % 5
        rp = 1 + h(seed, n, 60 + j) % (par - 1)
        on = h(seed, n, 70 + j) % (par + 1)
        inv.append({"item_name": iname, "on_hand": on, "reorder_point": rp,
                    "par_level": par, "unit_cost": cost})
    fact = {"account_holder": name, "entries": entries, "inventory": inv}
    comma = kind == 1
    if kind == 0:
        lines = [f"Account Statement - {name}"]
        for e in entries:
            cue = {"charge": CHARGE_CUES[0], "payment": PAY_CUES[0], "credit": CREDIT_CUES[0]}[e["entry_type"]]
            lines.append(f"{e['entry_ref']} | {cue} | {money(e['amount'], comma)}")
        lines.append("Stock count sheet")
        for it in inv:
            lines.append(f"{it['item_name']}: On hand {it['on_hand']}, Reorder at {it['reorder_point']}, "
                         f"Stock up to {it['par_level']}, Unit cost {money(it['unit_cost'], comma)}")
    elif kind == 1:
        lines = [f"Packet for {name}."]
        lines.append("Statement lines:")
        for e in entries:
            cue = {"charge": "billed", "payment": "paid by family", "credit": "discount"}[e["entry_type"]]
            lines.append(f"  {e['entry_ref']}  {cue}  {money(e['amount'], comma)}")
        lines.append("Merchandise count:")
        for it in inv:
            lines.append(f"  {it['item_name']} count {it['on_hand']} min {it['reorder_point']} "
                         f"par {it['par_level']} cost {money(it['unit_cost'], comma)}")
    else:
        parts = [f"Account for {name}. "]
        for e in entries:
            cue = {"charge": "charge", "payment": "deposit received", "credit": "write-off"}[e["entry_type"]]
            parts.append(f"Ref {e['entry_ref']}: {cue} of {money(e['amount'], comma)}. ")
        parts.append("Stock: ")
        for it in inv:
            parts.append(f"{it['item_name']} on hand {it['on_hand']}, reorder at {it['reorder_point']}, "
                         f"par {it['par_level']}, unit cost {money(it['unit_cost'], comma)}; ")
        lines = ["".join(parts)]
    text = "\n".join(lines)
    return text, fact


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, fact = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t938-{n:02d}", "sample_no": 938,
               "input": text, "facts": fact}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
