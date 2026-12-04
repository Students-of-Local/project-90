import argparse
import hashlib
import json
import sys


def digest_for(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def below(self, span):
        digest = digest_for(self.seed, self.n)
        self.n += 1
        if span <= 1:
            return 0
        return int.from_bytes(digest[:8], "big") % span

    def randint(self, lo, hi):
        return lo + self.below(hi - lo + 1)

    def pick(self, seq):
        return seq[self.below(len(seq))]


LIQUORS = (
    "Harbor Gold Rum 750ml",
    "Cedar Hill Bourbon 1L",
    "Northline Vodka 750ml",
    "Old Mill Gin 1L",
    "Silver Creek Tequila 750ml",
    "Red Lantern Whiskey 1L",
    "Baywater Brandy 750ml",
    "Copper Still Scotch 750ml",
    "Meadow Rye 1L",
    "Glasshouse Vermouth 750ml",
    "Dry County Bourbon 750ml",
    "Lumen Triple Sec 1L",
)
SUPPLIES = (
    "Cocktail Napkins",
    "Lime Juice 1L",
    "Simple Syrup 1L",
    "Orange Juice 1L",
    "Tonic Water 1L",
    "Club Soda 1L",
    "Bar Towels",
    "Swizzle Picks",
    "Olive Juice 750ml",
    "Grenadine 1L",
    "Cranberry Juice 1L",
    "Glass Rimmer Salt",
)
CUES = {
    "vendor": ("Vendor", "Distributor", "Supplier"),
    "storeroom": ("Storeroom", "Requisition", "House stock"),
    "discontinued": ("Discontinued", "No longer available", "Do not reorder"),
}
BARS = (
    "North Wharf Hotel Bar", "Cedar Room", "Lakeside Inn Tap", "Depot Lounge",
    "Orchard House Bar", "Fifth Street Tavern", "Millhouse Bar", "Lantern Club",
    "Bay Window Bar", "Kiln House",
)
PEOPLE = (
    "Jordan Hale", "Alex Quinn", "Riley Cole", "Casey Dalton", "Morgan Ellis",
    "Jamie Shah", "Avery Brooks", "Drew Navarro", "Parker Lind", "Skyler Cho",
)
SHIFTS = (
    "lunch", "dinner", "late service", "brunch", "holiday eve",
    "private buyout", "patio season", "game night", "wedding weekend", "festival week",
)
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
WORDS = ("ash", "birch", "cedar", "dune", "elm", "fern", "glen", "heath", "ivy", "juniper")
LANES = ("north", "south", "east", "west", "upper", "lower", "inner", "outer", "near", "far")
LOCS = ("speed rail", "back bar", "lowboy", "dry ledge", "server station", "reach-in", "cage shelf")
PURPOSES = (
    "Order liquors and supplies from the wholesaler, and requisition liquors and supplies kept in the building.",
    "Write the outside order for liquors and supplies, and the internal requisition for liquors and supplies.",
    "This packet is how the bar orders liquors and supplies and requisitions liquors and supplies before service.",
    "Build the liquor order, the supply order, the liquor requisition, and the supply requisition from the counts below.",
    "The closer orders liquors and supplies and requisitions liquors and supplies off this count.",
    "Turn the shelf count into an order for liquors and supplies and a requisition for liquors and supplies.",
    "Outside lines become the liquor and supply order. In-house lines become the liquor and supply requisition.",
    "Use the counts to order liquors, order supplies, requisition liquors, and requisition supplies.",
    "The count drives the liquor order, the supply order, the liquor requisition, and the supply requisition.",
    "Prepare one order covering liquors and supplies and one requisition covering liquors and supplies.",
)
NOTES = (
    "Count an open bottle as full only when the pour spout still clears the neck. Empty shells go in the breaker box and are not counted.",
    "The private dining well is on a different packet. Glassware and ice are not listed here.",
    "Walk from the speed rail to the lowboy, then the dry ledge. Sign in ink before leaving.",
    "Broken bottles belong on the spill log. They are not given a count on this packet.",
    "The patio setup is already put away. This packet covers the main bar only.",
    "Read each mark before adding a line to the outside order or the internal pull.",
    "The morning buyer picks the packet up from the tray by the office door.",
    "Do not borrow counts from last week. The shelf tonight is the only count that counts.",
    "Caps stay on the back bar bottles until the count is finished.",
    "The festival well was broken down at close and is not on this packet.",
)
GLOSSES = (
    "Shelf, still coming, and par are units. Pack is units in one case. Case cost is the price of one case.",
    "Counted, already ordered and not in, and build-to are units. Units in the case is the pack. The price is for one case.",
    "Shelf, par, and incoming are units. Case pack is units in one case. Case dollars is the price of that case.",
    "On this grid, shelf, incoming, and par are units. Pack is units in one case. Case dollars is one case.",
    "Here shelf, par, and incoming are units. Pack means units per case. Case dollars means one case.",
    "The card lists shelf, incoming, and par in units. Pack is units in one case. Case cost is one case.",
    "Marks separate shelf, par, and incoming unit counts. Pack is units in one case. Case dollars is one case.",
    "In each entry, shelf, par, and still coming are units. The case size is units in one case. The dollar figure is one case.",
    "Checklist figures for the shelf, the par, and still coming are units. Pack is units in one case. Cost is one case.",
    "Counted, still coming, and par are units. The pack figure is units in one case. The dollar figure is one case.",
)
FOOTERS = (
    "Leave the signed packet on the office spike for the morning buyer.",
    "The buyer places the outside order. The opener pulls the in-house lines.",
    "Both lists should be ready before the wholesaler cutoff.",
    "File one copy in the bar book and hand one copy to the opener.",
    "No additions after the signature. A new count needs a new packet.",
    "The office posts the outside list. The opener handles the in-house list.",
    "Drop the packet in the tray even when every open line already meets par.",
    "The banquet captain does not use this packet.",
    "Ink only. A pencil count gets redone.",
    "The opener reads this packet before setting the rail.",
)
ORDERS = (
    ("item", "cue", "loc", "oh", "oo", "par", "pack", "price"),
    ("cue", "item", "par", "oh", "oo", "pack", "price", "loc"),
    ("item", "pack", "price", "cue", "loc", "oh", "par", "oo"),
    ("price", "pack", "item", "oh", "oo", "par", "loc", "cue"),
    ("item", "oh", "par", "oo", "cue", "pack", "price", "loc"),
    ("loc", "item", "cue", "par", "oh", "oo", "price", "pack"),
    ("item", "par", "oh", "oo", "price", "cue", "pack", "loc"),
    ("cue", "loc", "pack", "item", "price", "oo", "par", "oh"),
    ("oh", "par", "oo", "item", "cue", "pack", "price", "loc"),
    ("par", "cue", "item", "loc", "price", "pack", "oh", "oo"),
)
SEPS = (" | ", " :: ", " ; ", " / ", " ~ ", " || ", " -- ", " // ", " .. ", " >< ")
LABELS = {
    "item": "Item", "cue": "Mark", "loc": "Kept", "oh": "Shelf",
    "oo": "Still coming", "par": "Par", "pack": "Pack", "price": "Case cost",
}


def shorts(draw, theme, slot, kind):
    if theme == 0 and slot == 0:
        oh, oo, pack, gap = 0, 0, 6, draw.randint(8, 14)
    elif theme == 1 and slot == 1:
        oh, oo, pack, gap = draw.randint(0, 2), 0, 1, draw.randint(1, 4)
    elif theme == 2 and slot == 0:
        oh, oo, pack, gap = draw.randint(1, 5), draw.randint(0, 2), 12, 1
    elif theme == 3:
        pack = 12 if slot % 2 else 6
        oo = draw.randint(6, 10)
        oh = draw.randint(0, 2)
        gap = draw.randint(1, 3)
    elif theme == 4:
        pack = 1 if kind == "supply" else 6
        oh, oo = 0, 0
        gap = 1 if slot == 4 else draw.randint(1, 3)
    elif theme == 5:
        pack = 24 if kind == "supply" or slot == 0 else 12
        oh = draw.randint(0, 4)
        oo = draw.randint(0, 2)
        gap = draw.randint(13, 20)
    elif theme == 6:
        pack = 6 if kind == "liquor" else 10
        oh = draw.randint(0, 4)
        oo = 0
        gap = draw.randint(1, 3) * pack
    elif theme == 7 and slot >= 2:
        pack = 1 if kind == "supply" else 12
        oh, oo, gap = 0, 0, draw.randint(4, 9)
    elif theme == 8 and slot == 4:
        oh, oo, pack, gap = 0, 0, 12, draw.randint(12, 18)
    elif theme == 9 and slot < 2:
        pack = 6 if kind == "liquor" else 12
        oh = draw.randint(0, 3)
        oo = draw.randint(0, 2)
        gap = pack + draw.randint(1, pack - 1)
    else:
        pack = draw.pick((6, 12) if kind == "liquor" else (1, 10, 12))
        oh = draw.randint(0, 6)
        oo = draw.randint(0, 3)
        gap = draw.randint(1, 11)
        if pack != 1 and gap % pack == 0:
            gap += 1
    return oh, oo, oh + oo + gap, pack


def covered(draw, theme, which):
    mode = (theme + which) % 3
    if mode == 0:
        par = draw.randint(4, 12)
        return par, 0, par, 6 if theme % 2 == 0 else 12
    if mode == 1:
        par = draw.randint(6, 14)
        oo = draw.randint(1, par)
        return par - oo, oo, par, 1 if theme % 2 else 6
    par = draw.randint(4, 9)
    return par + draw.randint(2, 6), draw.randint(0, 2), par, 12 if theme % 2 == 0 else 10


def take(draw, kind, used):
    pool = LIQUORS if kind == "liquor" else SUPPLIES
    choices = [name for name in pool if name not in used]
    item = choices[draw.randint(0, len(choices) - 1)]
    used.add(item)
    return item


def cents(draw, kind, theme):
    dollars = draw.randint(84, 180) if kind == "liquor" else draw.randint(6, 36)
    if theme == 6:
        quarters = 0
    elif theme == 9:
        quarters = draw.pick((25, 50, 75))
    else:
        quarters = draw.pick((0, 25, 50, 75))
    return dollars * 100 + quarters


def make(draw, theme, used, kind, source, slot, nums):
    on_hand, on_order, par, pack = nums
    item = take(draw, kind, used)
    value = cents(draw, kind, theme) / 100.0
    cue = CUES[source][(theme + slot + draw.randint(0, 2)) % 3]
    loc = LOCS[draw.randint(0, len(LOCS) - 1)]
    return {
        "item": item,
        "source": source,
        "on_hand": on_hand,
        "on_order": on_order,
        "par": par,
        "pack_size": pack,
        "case_price": value,
        "cue": cue,
        "price_s": "%.2f" % value,
        "loc": loc,
    }


def shuffle(draw, rows):
    items = list(rows)
    j = len(items) - 1
    while j > 0:
        k = draw.randint(0, j)
        items[j], items[k] = items[k], items[j]
        j -= 1
    return items


def build_one(draw, index):
    theme = index % 10
    header = {
        "bar": BARS[index % 10],
        "person": PEOPLE[index % 10],
        "shift": SHIFTS[index % 10],
        "anchor": WORDS[index % 10] + " " + LANES[(index // 10) % 10],
        "month": MONTHS[draw.randint(0, 11)],
        "day": draw.randint(2, 27),
        "style": theme,
    }
    used = set()
    disc = "liquor" if theme % 2 == 0 else "supply"
    specs = (
        (0, "liquor", "vendor"),
        (1, "supply", "vendor"),
        (2, "liquor", "storeroom"),
        (3, "supply", "storeroom"),
        (4, disc, "discontinued"),
    )
    lines = []
    for slot, kind, source in specs:
        nums = shorts(draw, theme, slot, kind)
        lines.append(make(draw, theme, used, kind, source, slot, nums))
    kind = "supply" if theme % 2 == 0 else "liquor"
    source = "vendor" if theme % 2 == 0 else "storeroom"
    lines.append(make(draw, theme, used, kind, source, 5, covered(draw, theme, 0)))
    if theme % 3 == 0:
        lines.append(make(draw, theme, used, "liquor", "storeroom", 6, covered(draw, theme, 1)))
    return header, shuffle(draw, lines)


def show(line, key):
    if key == "item":
        return line["item"]
    if key == "cue":
        return line["cue"]
    if key == "loc":
        return line["loc"]
    if key == "oh":
        return str(line["on_hand"])
    if key == "oo":
        return str(line["on_order"])
    if key == "par":
        return str(line["par"])
    if key == "pack":
        return str(line["pack_size"])
    return "$" + line["price_s"]


def render(header, lines):
    style = header["style"]
    order = ORDERS[style]
    sep = SEPS[style]
    head = sep.join(LABELS[key] for key in order)
    body = "\n".join(sep.join(show(line, key) for key in order) for line in lines)
    parts = (
        header["bar"],
        "Packet %s. Shift %s. Counted by %s on %s %d, 2026." % (
            header["anchor"], header["shift"], header["person"], header["month"], header["day"]
        ),
        PURPOSES[style],
        NOTES[style],
        GLOSSES[style],
        head,
        body,
        FOOTERS[style],
    )
    return "\n".join(parts) + "\n"


def fact_line(line):
    return {
        "item": line["item"],
        "source": line["source"],
        "on_hand": line["on_hand"],
        "on_order": line["on_order"],
        "par": line["par"],
        "pack_size": line["pack_size"],
        "case_price": line["case_price"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    draw = Draw(args.seed)
    index = 0
    while index < args.per_task:
        header, lines = build_one(draw, index)
        row = {
            "id": "v-t918-%02d" % index,
            "sample_no": 918,
            "input": render(header, lines),
            "facts": {"lines": [fact_line(line) for line in lines]},
        }
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")
        index += 1


if __name__ == "__main__":
    main()
