import argparse
import hashlib
import json
import sys

TASK_SAMPLE = 918
TASK_ID = "2233"

BAR_NAMES = ["Copper Door Tavern", "Lantern Hill Pub", "The Blue Anchor", "Ferrow Street Lounge", "Marlow & Finch", "Oakridge Social House"]
VENDORS = ["Harbor Supply Co", "Bayline Foods", "Northgate Wine Merchants", "Pinecrest Beverage", "Ironside Distributors"]
ITEM_NAMES = [
    "Aldous Gin 750ml", "Corvine Vodka 750ml", "Tallow Bourbon 750ml", "Lime Juice 1L", "Simple Syrup 1L",
    "Dry Vermouth 1L", "Angostura Bitters 200ml", "Cocktail Napkins", "Stir Sticks", "Bar Towels",
    "Maraschino Cherries 1L", "Ginger Beer 355ml", "Pilsner Keg 15gal", "Red Wine House 750ml", "Orange Peels Tub",
]


def rnd(seed, n, label, mod):
    h = hashlib.sha256(f"{seed}-{n}-{label}".encode()).hexdigest()
    return int(h, 16) % mod


def make_item(seed, n, k):
    name = ITEM_NAMES[rnd(seed, n, f"name{k}", len(ITEM_NAMES))]
    vendor = VENDORS[rnd(seed, n, f"vend{k}", len(VENDORS))]
    pack = [1, 6, 10, 12, 24][rnd(seed, n, f"pack{k}", 5)]
    par = 4 + rnd(seed, n, f"par{k}", 12)
    rp = max(1, par // 3 + rnd(seed, n, f"rp{k}", 2))
    on_hand = rnd(seed, n, f"oh{k}", par + 2)
    storeroom = rnd(seed, n, f"sr{k}", 14)
    price_cents = 25 + rnd(seed, n, f"pr{k}", 2400)
    price = round(price_cents / 100, 2)
    return {
        "name": name, "vendor": vendor, "on_hand": on_hand, "reorder_point": rp,
        "par": par, "storeroom_stock": storeroom, "pack_size": pack, "unit_price": price,
    }


def render(bar, items, layout):
    if layout == 0:
        lines = [f"STOCK COUNT - {bar}", "Item | Vendor | On hand | Reorder pt | Par | Storeroom | Case pack | Unit price"]
        for it in items:
            lines.append(f"{it['name']} | {it['vendor']} | {it['on_hand']} | {it['reorder_point']} | {it['par']} | {it['storeroom_stock']} | {it['pack_size']} | {it['unit_price']}")
        return "\n".join(lines)
    if layout == 1:
        parts = [f"Bar sheet for {bar}."]
        for it in items:
            parts.append(f"We have {it['name']} from {it['vendor']}: {it['on_hand']} on the shelf, reorder at {it['reorder_point']}, par {it['par']}, storeroom holds {it['storeroom_stock']}, cases of {it['pack_size']} at ${it['unit_price']} each.")
        return " ".join(parts)
    out = [f"Packet for {bar}", "Section A - shelf counts"]
    for it in items:
        out.append(f"- {it['name']} ({it['vendor']}) on hand {it['on_hand']}; YTD par {it['par']}, ROP {it['reorder_point']}")
    out.append("Section B - storeroom and pricing")
    for it in items:
        out.append(f"- {it['name']}: storeroom {it['storeroom_stock']}, pack {it['pack_size']}, unit price {it['unit_price']} dollars")
    return "\n".join(out)


def build(seed, n):
    bar = BAR_NAMES[rnd(seed, n, "bar", len(BAR_NAMES))]
    count = 2 + rnd(seed, n, "count", 4)
    items = [make_item(seed, n, k) for k in range(count)]
    layout = rnd(seed, n, "layout", 3)
    text = render(bar, items, layout)
    facts = {"bar_name": bar, "items": items}
    return {"id": f"d-s{seed}-t{TASK_SAMPLE}-{n:02d}", "sample_no": TASK_SAMPLE, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
