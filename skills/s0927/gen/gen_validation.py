import argparse
import hashlib
import json
import sys

SITES = [
    "Riverside Community Center",
    "Northgate Office Tower",
    "Lakeside Medical Annex",
    "Harborview School",
    "Maple Court Apartments",
    "Eastfield Warehouse",
    "Cedar Grove Library",
    "Summit Fitness Club",
    "Willow Creek Church",
    "Parkside Retail Plaza",
    "Granite Hall Museum",
    "Brookfield Transit Hub",
]

SUPPLY_ITEMS = [
    "Floor cleaner concentrate",
    "Trash liners 40 gallon",
    "Paper towel rolls",
    "Mop heads",
    "Glass cleaner",
    "Disinfectant spray",
    "Hand soap refill",
    "Toilet tissue",
    "Microfiber cloths",
    "Floor finish",
    "Carpet spotter",
    "Air freshener",
]

EQUIP_ITEMS = [
    "Upright vacuum",
    "Floor buffer",
    "Janitor cart",
    "Wet/dry vacuum",
    "Carpet extractor",
    "Push broom",
    "Dust mop",
    "Safety cone",
    "Key set",
    "Step ladder",
    "Backpack vacuum",
    "Scrub brush",
]

COUNTERS = ["M. Alvarez", "J. Chen", "R. Patel", "T. Nguyen", "S. Brooks", "L. Ortiz"]
DATES = ["2026-03-14", "2026-04-02", "2026-04-19", "2026-05-07", "2026-05-23", "2026-06-11"]


def money(x):
    return f"${x:,.2f}"


def num(x):
    return f"{x:,.2f}"


def t1(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"{it['item']} | {it['cue']} | on hand {it['on_hand']}; damaged {it['damaged']}; on order {it['on_order']}; par {it['par_level']}; reorder {it['reorder_point']}; pack {it['pack_size']}; case {money(it['case_price'])}"
        )
    return (
        f"STOCK AND EQUIPMENT COUNT SHEET\nSite: {site}\nRequisition approval limit: {money(approval)}\n\n"
        + "\n".join(lines)
        + f"\n\nCounted by {meta['counter']} on {meta['date']}."
    )


def t2(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"Item: {it['item']}. Type: {it['cue']}. Count {it['on_hand']}, of which {it['damaged']} out of service. Open order {it['on_order']}. Target {it['par_level']}. Trigger {it['reorder_point']}. Pack of {it['pack_size']} at {num(it['case_price'])} dollars per case."
        )
    return (
        f"CLOSET INVENTORY — {site}\nApproval ceiling per requisition: {num(approval)} dollars\n\n"
        + "\n".join(lines)
    )


def t3(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"{it['item']} — {it['cue']}\n  counted {it['on_hand']} / damaged {it['damaged']} / on order {it['on_order']}\n  par {it['par_level']}, reorder at {it['reorder_point']}, pack {it['pack_size']}, case price {num(it['case_price'])}"
        )
    return (
        f"REQUISITION PACKET\nBuilding: {site}\nSupervisor approval required above {num(approval)} USD.\n\n"
        + "\n".join(lines)
    )


def t4(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"{it['item']} ({it['cue']}) on_hand={it['on_hand']} damaged={it['damaged']} on_order={it['on_order']} par={it['par_level']} reorder_point={it['reorder_point']} pack_size={it['pack_size']} case_price={num(it['case_price'])}"
        )
    return (
        f"JANITORIAL SUPPLY ROOM WALKTHROUGH\n{site}\nApproval limit {num(approval)}\n\n"
        + "\n".join(lines)
    )


def t5(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"{it['item']}; {it['cue']}; stock {it['on_hand']}; broken {it['damaged']}; inbound {it['on_order']}; par {it['par_level']}; min {it['reorder_point']}; case pack {it['pack_size']}; unit case cost {num(it['case_price'])}."
        )
    return (
        f"PURCHASING REGISTER EXTRACT\nSite {site}. Requisition approval threshold {num(approval)}.\n\n"
        + "\n".join(lines)
    )


def t6(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"{meta['date']} {it['item']} [{it['cue']}] received {it['on_order']}; shelf count {it['on_hand']}; unusable {it['damaged']}; par {it['par_level']}; reorder {it['reorder_point']}; pack {it['pack_size']}; case {num(it['case_price'])}."
        )
    return (
        f"DELIVERY AND STOCK LOG\n{site}\nApproval limit for orders: {num(approval)}\n\n"
        + "\n".join(lines)
    )


def t7(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"{it['item']} ({it['cue']}) — on hand: {it['on_hand']}; damaged: {it['damaged']}; on order: {it['on_order']}; par: {it['par_level']}; reorder point: {it['reorder_point']}; pack size: {it['pack_size']}; case price: {num(it['case_price'])}."
        )
    return (
        f"WORK ORDER PACKET — {site}\nApproval limit {num(approval)}\n\n"
        + "\n".join(lines)
    )


def t8(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"{it['item']} | {it['cue']} | {it['on_hand']} on hand | {it['damaged']} damaged | {it['on_order']} on order | par {it['par_level']} | reorder {it['reorder_point']} | pack {it['pack_size']} | {num(it['case_price'])} per case"
        )
    return (
        f"INVENTORY COUNT — {site}\nRequisition cap {num(approval)}\n\n"
        + "\n".join(lines)
    )


def t9(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"- {it['item']} ({it['cue']}): counted {it['on_hand']}, damaged {it['damaged']}, on order {it['on_order']}, par {it['par_level']}, reorder at {it['reorder_point']}, pack {it['pack_size']}, case price {num(it['case_price'])}"
        )
    return (
        f"SUPPLY CLOSET AUDIT\n{site}\nApproval limit: {num(approval)}\n\n"
        + "\n".join(lines)
    )


def t10(site, approval, items, meta):
    lines = []
    for it in items:
        lines.append(
            f"{it['item']} [{it['cue']}] stock={it['on_hand']} damaged={it['damaged']} order={it['on_order']} par={it['par_level']} reorder={it['reorder_point']} pack={it['pack_size']} price={num(it['case_price'])}"
        )
    return (
        f"MAINTENANCE STOCK SHEET\n{site}\nApproval limit {num(approval)}\n\n"
        + "\n".join(lines)
    )


TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]


def gen_row(seed, n, per_task):
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    base = int.from_bytes(h[0:2], "big")
    site = SITES[(base + n) % len(SITES)]
    approval = 500 + (int.from_bytes(h[2:4], "big") % 46) * 50
    num_items = 2 + h[4] % 3
    counter = COUNTERS[int.from_bytes(h[5:7], "big") % len(COUNTERS)]
    date = DATES[int.from_bytes(h[7:9], "big") % len(DATES)]
    meta = {"counter": counter, "date": date}

    items = []
    facts_items = []
    used = set()
    for j in range(num_items):
        if j == 0:
            kind = "supply"
        elif j == 1:
            kind = "equipment"
        else:
            kind = "supply" if h[9 + j] % 2 == 0 else "equipment"
        catalog = SUPPLY_ITEMS if kind == "supply" else EQUIP_ITEMS
        idx = int.from_bytes(h[10 + j:12 + j], "big") % len(catalog)
        name = catalog[idx]
        while name in used:
            idx = (idx + 1) % len(catalog)
            name = catalog[idx]
        used.add(name)

        on_hand = int.from_bytes(h[12 + j:14 + j], "big") % 25
        damaged = int.from_bytes(h[14 + j:16 + j], "big") % (on_hand + 1)
        on_order = int.from_bytes(h[16 + j:18 + j], "big") % 6
        par = on_hand + 4 + int.from_bytes(h[18 + j:20 + j], "big") % 20
        if kind == "supply":
            rop = int.from_bytes(h[20 + j:22 + j], "big") % max(1, par // 2 + 1)
            pack = 2 + int.from_bytes(h[22 + j:24 + j], "big") % 10
            cue = ["supply", "consumable", "chemical"][int.from_bytes(h[24 + j:26 + j], "big") % 3]
        else:
            rop = 0
            pack = 1
            cue = ["equipment", "machine", "tool"][int.from_bytes(h[24 + j:26 + j], "big") % 3]
        price_cents = 500 + int.from_bytes(h[26 + j:28 + j], "big") % 20000
        case_price = price_cents / 100.0

        items.append(
            {
                "item": name,
                "cue": cue,
                "on_hand": on_hand,
                "damaged": damaged,
                "on_order": on_order,
                "par_level": par,
                "reorder_point": rop,
                "pack_size": pack,
                "case_price": case_price,
            }
        )
        facts_items.append(
            {
                "item": name,
                "kind": kind,
                "on_hand": on_hand,
                "damaged": damaged,
                "on_order": on_order,
                "par_level": par,
                "reorder_point": rop,
                "pack_size": pack,
                "case_price": case_price,
            }
        )

    tmpl = TEMPLATES[n % len(TEMPLATES)]
    text = tmpl(site, approval, items, meta)
    facts = {"site": site, "approval_limit": approval, "items": facts_items}
    row_id = f"v-t927-{n:02d}"
    return {"id": row_id, "sample_no": 927, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = gen_row(args.seed, n, args.per_task)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
