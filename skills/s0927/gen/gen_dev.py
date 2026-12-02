import argparse
import hashlib
import json
import sys

SITES = [
    "Northgate Middle School", "Harbor Supply Co Annex", "Riverside Clinic",
    "Cedar Hill Library", "Summit Office Park", "Lakeview Apartments Block C",
    "Eastfield Community Center", "Old Mill Warehouse", "Pine Ridge Elementary",
    "Westgate Medical Plaza",
]
SUPPLY_NAMES = [
    "Floor Cleaner Concentrate", "Mop Heads", "Trash Liners 40x46",
    "Paper Towel Rolls", "Glass Cleaner", "Disinfectant Wipes",
    "Toilet Bowl Cleaner", "Hand Soap Refill", "Microfiber Cloths",
    "Degreaser",
]
EQUIP_NAMES = [
    "Wet/Dry Vacuum", "Floor Buffer", "Janitor Cart", "Carpet Extractor",
    "Backpack Blower", "Push Broom Set", "Mop Bucket Wringer",
]


def rnd(seed, n, tag):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(h[:12], 16)


def pick(seq, seed, n, tag):
    return seq[rnd(seed, n, tag) % len(seq)]


def build_item(seed, n, idx, kind):
    names = SUPPLY_NAMES if kind == "supply" else EQUIP_NAMES
    name = pick(names, seed, n, f"name{idx}")
    if kind == "supply":
        pack = [1, 6, 10, 12, 5, 24][rnd(seed, n, f"pk{idx}") % 6]
        par = 4 + rnd(seed, n, f"par{idx}") % 30
        reorder = rnd(seed, n, f"ro{idx}") % max(1, par // 2)
        on_hand = rnd(seed, n, f"oh{idx}") % (par + 3)
        damaged = rnd(seed, n, f"dm{idx}") % (on_hand + 1) if on_hand else 0
        on_order = rnd(seed, n, f"oo{idx}") % 4
        price = round(5 + (rnd(seed, n, f"pr{idx}") % 60000) / 100.0, 2)
    else:
        pack = 1
        par = 1 + rnd(seed, n, f"par{idx}") % 3
        reorder = 0
        on_hand = rnd(seed, n, f"oh{idx}") % (par + 2)
        damaged = rnd(seed, n, f"dm{idx}") % (on_hand + 1) if on_hand else 0
        on_order = 0
        price = round(80 + (rnd(seed, n, f"pr{idx}") % 150000) / 100.0, 2)
    return {
        "item": name,
        "kind": kind,
        "on_hand": on_hand,
        "damaged": damaged,
        "on_order": on_order,
        "par_level": par,
        "reorder_point": reorder,
        "pack_size": pack,
        "case_price": price,
    }


def fmt_money(x, n_commas):
    if n_commas and x >= 1000:
        return f"${x:,.2f}"
    return f"${x:.2f}"


def render(facts, seed, n):
    style = rnd(seed, n, "style") % 3
    lines = []
    if style == 0:
        lines.append(f"{facts['site']} custodial stock count sheet.")
    elif style == 1:
        lines.append("Custodial stock and equipment count sheet for the following site:")
        lines.append(facts["site"])
    else:
        lines.append(f"Count sheet, prepared for {facts['site']}.")
    lim = facts["approval_limit"]
    lines.append(f"Supervisor approval threshold: {fmt_money(lim, rnd(seed, n, 'lc') % 2 == 0)}.")
    lines.append("")
    for i, it in enumerate(facts["items"]):
        c = rnd(seed, n, f"cm{i}") % 2 == 0
        kind_word = "supply" if it["kind"] == "supply" else "equipment"
        if rnd(seed, n, f"ab{i}") % 2 == 0:
            ab = "qty on hand"
        else:
            ab = "on hand"
        parts = [f"Item: {it['item']} ({kind_word}).",
                 f"{ab} {it['on_hand']}, damaged {it['damaged']}, on order {it['on_order']}.",
                 f"Par level {it['par_level']}, reorder point {it['reorder_point']}, pack size {it['pack_size']}, case price {fmt_money(it['case_price'], c)}."]
        lines.append(" ".join(parts))
    return "\n".join(lines)


def make_row(seed, n):
    site = pick(SITES, seed, n, "site")
    count = 2 + rnd(seed, n, "count") % 4
    items = []
    for i in range(count):
        kind = "equipment" if rnd(seed, n, f"kind{i}") % 3 == 0 else "supply"
        items.append(build_item(seed, n, i, kind))
    # ensure unique item names
    seen = set()
    uniq = []
    for it in items:
        if it["item"] in seen:
            continue
        seen.add(it["item"])
        uniq.append(it)
    items = uniq
    limit = round(100 + (rnd(seed, n, "lim") % 300000) / 100.0, 2)
    if rnd(seed, n, "limint") % 2 == 0:
        limit = float(int(limit))
    facts = {"site": site, "approval_limit": limit, "items": items}
    text = render(facts, seed, n)
    return {
        "id": f"d-s{seed}-t927-{n:02d}",
        "sample_no": 927,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    out = sys.stdout
    for n in range(a.per_task):
        out.write(json.dumps(make_row(a.seed, n), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
