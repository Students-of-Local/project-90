#!/usr/bin/env python3
"""Blind validation rows: carpentry packets, not labeled worksheets."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1305

CLIENTS = [
    "Harbor Supply Co",
    "Elm Street Bakery",
    "Red Lantern Books",
    "Calder Family Trust",
    "Westbrook Library Board",
    "Marigold Day School",
    "Orchard Lane Apartments",
    "Brightwater Chapel",
    "Fieldstone Veterinary",
    "Larkspur Dental",
]
EMPLOYERS = [
    "Northline Millwork",
    "Kessler Cabinets",
    "Brookside Construction",
    "Hearth and Beam Co",
    "Lantern Framing",
    "Oakmont Interiors",
    "Sable Joinery",
    "Ridgeform Carpentry",
    "Copper Nail Studio",
    "Vesper Built LLC",
]
JOBS = [
    "Deck Rebuild",
    "Kitchen soffit",
    "Stair railing",
    "Window casing",
    "Basement partition",
    "Porch posts",
    "Closet shelving",
    "Reception desk",
    "Attic hatch",
    "Mudroom bench",
    "Storefront trim",
    "Choir loft rail",
    "Exam room base",
    "Dock bumper",
    "Classroom cubbies",
    "Pantry shelves",
    "Office wainscot",
    "Garage header",
    "Laundry niche",
    "Entry door jamb",
]
ITEMS = [
    "Pressure treated deck plank",
    "Deck screw box",
    "Cedar fascia board",
    "Joist hanger",
    "Birch plywood sheet",
    "Finish nail box",
    "Poplar casing stick",
    "Wood glue bottle",
    "Fir fence post",
    "Concrete anchor",
    "Oak stair tread",
    "Handrail blank",
    "Shelf pin pack",
    "Maple edge band",
    "Drawer slide pair",
    "Brass hinge pair",
    "Sandpaper sleeve",
    "Stain quart can",
    "Primer gallon can",
    "Shim bundle",
    "Weatherstrip roll",
    "Blocking stock",
    "Construction adhesive tube",
    "Lag screw box",
    "Exterior caulk tube",
    "Pine stud",
    "Panel sheet",
    "Door slab blank",
    "Corner bead stick",
    "Toggle bolt pack",
    "Cedar baluster",
    "Oak newel post",
    "Felt paper roll",
    "Flashing strip",
    "Backer rod spool",
]
PLACES = [
    "Bayfield",
    "Redhook",
    "Millford",
    "Oakdale",
    "Westlan",
    "Cedarport",
    "Harrow",
    "Dunwick",
    "Brighthill",
    "Stoneferry",
]
LETTERS = list("ABCDEFGHJKLMNPQRSTUVWXYZ")
QTYS = [1, 3, 4, 5, 6, 7, 8, 9, 12, 14, 16, 18, 20, 24, 28, 30, 36, 40, 48, 60, 72, 96, 120, 0.5, 1.5, 2.5, 3.5, 4.5, 6.5, 8.5, 10, 15, 21, 27, 33]
COSTS = [0.75, 1.25, 2.25, 3.5, 4.25, 4.75, 5.5, 6.5, 7.25, 8.5, 9.25, 11, 12.5, 13.75, 14.25, 16.5, 18.75, 19.5, 22, 27, 29.5, 33, 35, 42.5, 48, 55, 63, 8]
HOURS = [3, 4, 5.5, 6, 6.5, 7.5, 8, 9.5, 10, 11.5, 12, 14.5, 16, 18, 20, 24, 28, 32, 36, 40]
RATES = [38, 39.5, 41.75, 42, 44.5, 45, 47.25, 48, 49, 52, 53.5, 55, 58, 62.5, 65, 70, 75, 85]
MARKUPS = [0, 5, 7, 8, 10, 11, 12, 15, 18, 20, 22, 25, 30]
BIG_QTYS = [1250, 2400, 3600]
EDGE_QTY = [0.5, 1.5, 2.5, 3.5]
EDGE_COST = [0.75, 1.25, 2.25, 4.75]
EDGE_HOURS = [6.5, 7.5, 9.5, 11.5]
EDGE_RATES = [41.75, 44.5, 47.25, 62.5]
COUNTS = [3, 2, 4, 1, 5, 2, 3, 4, 3, 1]


class Draw:
    def __init__(self, seed, start):
        self.seed = str(seed)
        self.n = start

    def pick(self, seq):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return seq[int.from_bytes(digest, "big") % len(seq)]


def phrase_in(hay, needle):
    hay_words = hay.split()
    needle_words = needle.split()
    if not needle_words or len(needle_words) > len(hay_words):
        return False
    width = len(needle_words)
    for index in range(len(hay_words) - width + 1):
        if hay_words[index:index + width] == needle_words:
            return True
    return False


def conflicts(candidate, chosen):
    for other in chosen:
        if candidate == other or phrase_in(candidate, other) or phrase_in(other, candidate):
            return True
    return False


def take_string(draw, pool, chosen):
    for _ in range(len(pool) * 2):
        candidate = draw.pick(pool)
        if not conflicts(candidate, chosen):
            return candidate
    return None


def numkey(value):
    return f"{float(value):.4f}"


def take_num(draw, pool, used):
    for _ in range(len(pool) * 2):
        candidate = draw.pick(pool)
        if numkey(candidate) not in used:
            used.add(numkey(candidate))
            return candidate
    for candidate in pool:
        if numkey(candidate) not in used:
            used.add(numkey(candidate))
            return candidate
    return None


def canon(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def show(value, mode):
    number = canon(value)
    if mode == "comma":
        if isinstance(number, int) and abs(number) >= 1000:
            return f"{number:,}"
        return show(number, "plain")
    if mode == "dollar":
        if isinstance(number, int):
            return f"${number}"
        return f"${number:.2f}"
    if mode == "cents":
        if isinstance(number, int):
            return f"{number}.00"
        return f"{number:.2f}"
    if isinstance(number, int):
        return str(number)
    return f"{number:.4f}".rstrip("0").rstrip(".")


def show_pct(value, words):
    core = show(value, "plain")
    if words:
        return core + " percent"
    return core + "%"


def bounded(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before_ok = at == 0 or not text[at - 1].isalnum()
        after = at + len(phrase)
        after_ok = after == len(text) or not text[after].isalnum()
        if before_ok and after_ok:
            return True
        start = at + 1


def material_line(layout, item, qty, cost):
    if layout == 4 and isinstance(canon(qty), int) and abs(canon(qty)) >= 1000:
        q = show(qty, "comma")
    else:
        q = show(qty, "plain")
    if layout == 0:
        return f"{item} pulled {q} and billed {show(cost, 'cents')} dollars a piece"
    if layout == 1:
        return f"{item} -- draw {q} -- last invoice {show(cost, 'dollar')} each"
    if layout == 2:
        return f"{item} ship {q} priced {show(cost, 'plain')}"
    if layout == 3:
        return f"{item}: delivery count {q}, price book {show(cost, 'dollar')} dollars a piece"
    if layout == 4:
        return f"{item} -- {q} pieces -- {show(cost, 'cents')} dollars each"
    if layout == 5:
        return f"{q} pieces of {item}, tag shows {show(cost, 'plain')} a piece"
    if layout == 6:
        return f"{show(cost, 'dollar')} each for {q} pieces named {item}"
    if layout == 7:
        return f"{item}: stage {q} pieces, piece price on the tag reads {show(cost, 'cents')}"
    if layout == 8:
        return f"From the walk, {item} comes to {q} pieces and the yard quote showed {show(cost, 'plain')} a piece."
    return f"Cage draw for {item} counted {q} with the last paid figure {show(cost, 'cents')} a piece."


def render(layout, who, job, lines, hours, rate, pct, code, place):
    h = show(hours, "plain")
    r = show(rate, "plain")
    block = "\n".join(lines)
    if layout == 0:
        body = [
            "NORTH COUNTY LUMBER",
            f"Yard ticket {code}",
            f"Town {place}",
            "BILL TO",
            who,
            "LOAD TAG",
            job,
            f"Sold to the client {who}.",
            f"The carpentry on this ticket is {job}.",
            "Driver left the bundle inside the side gate. A sticker was torn, so the counter recopied the pull lines.",
            "Nothing on this invoice is extended. Prepare the cost estimate from these lines.",
            block,
            "Crew slip clipped behind the yard invoice:",
            f"Carpenters logged {h} hours on this job and carry {r} dollars an hour.",
            f"Folder stamp puts {pct} on materials and labor together when the cost estimate is prepared.",
            "County tax stays off this sheet.",
        ]
    elif layout == 1:
        body = [
            "SHOP OFFICE PACKET",
            f"File {code}",
            f"Town {place}",
            "EMPLOYER NAME",
            who,
            "SHOP REQUEST",
            job,
            f"Internal packet for the employer {who}.",
            f"Shop request covers {job}.",
            f"The standing sheet adds {pct} after materials and labor are extended.",
            "In-house work has no tax line.",
            "Time sheet from the lead carpenter",
            f"Booked {h} hours.",
            f"Burdened shop charge runs {r} dollars an hour.",
            "Purchasing register",
            block,
            "Prepare the cost estimate for the employer from this packet. Lines are not extended.",
        ]
    elif layout == 2:
        body = [
            "From the estimating desk",
            f"Thread {code}",
            f"Desk town {place}",
            "CLIENT ON THE THREAD",
            who,
            "SUBJECT WORK",
            job,
            f"Thread about work for the client {who}.",
            f"Subject work is {job}.",
            "Copied yard mail. Prices below are per piece and nothing is extended.",
            block,
            "Foreman note",
            f"Put {h} hours on the crew card and use {r} dollars an hour.",
            f"Client agreement adds {pct} for overhead and profit on materials and labor together.",
            "Use this thread to prepare the cost estimate for the client.",
        ]
    elif layout == 3:
        body = [
            "DELIVERY LOG AND PRICE BOOK",
            f"Packet {code}",
            f"Town {place}",
            "RECEIVED FOR",
            who,
            "JOB FOLDER",
            job,
            f"Received for the client {who}.",
            f"Folder name is {job}.",
            "Each row pairs the delivery count with the price book.",
            block,
            "Labor card in the same folder",
            f"Crew card shows {h} hours and {r} dollars an hour.",
            f"Markup schedule adds {pct} on the sum of materials and labor while the cost estimate is prepared.",
            "Prepare the cost estimate for the client. Do not add a hauling fee.",
        ]
    elif layout == 4:
        body = [
            "FIELD TAKEOFF",
            f"Sheet {code}",
            f"Town {place}",
            "TAKEN FOR THE CLIENT",
            who,
            "SITE WORK",
            job,
            f"Takeoff for the client {who}.",
            f"Site work is {job}.",
            "Tape notes from the site, with shelf prices copied off the truck sheet the same afternoon.",
            "Prepare the cost estimate from this takeoff. Lines are not extended.",
            block,
            "Carpenter time",
            f"Allow {h} hours with a charge running {r} dollars an hour.",
            f"Takeoff overhead and profit {pct} applies to materials and labor together.",
            "Sales tax is outside this takeoff.",
        ]
    elif layout == 5:
        body = [
            "SCRATCH PAD",
            f"Pad {code}",
            f"Town {place}",
            "PAD FOR THE EMPLOYER",
            who,
            "REQUEST WRITTEN AS",
            job,
            f"Pad for the employer {who}.",
            f"The request names {job}.",
            "These notes are jumbled. Prepare the cost estimate for the employer from them.",
            f"Margin in the corner {pct} covers materials and labor together.",
            f"Crew time beside the sketch {h} hours",
            f"Shop charge under the sketch {r} dollars an hour",
            block,
            "The pad has no extensions and no tax.",
        ]
    elif layout == 6:
        body = [
            "PURCHASE ORDER",
            f"Order {code}",
            f"Town {place}",
            "BUYER",
            who,
            "ORDER DESCRIBES",
            job,
            f"The buyer is the employer {who}.",
            f"The order describes {job}.",
            f"Fee block adds {pct} after materials and labor are extended. Leave the tax box blank.",
            "Material lines follow, price first.",
            block,
            f"Charge {r} dollars an hour across {h} hours.",
            "Prepare the cost estimate for the employer from this order.",
        ]
    elif layout == 7:
        body = [
            "MEMO",
            f"Memo {code}",
            f"Materials desk in {place}",
            "CLIENT NAMED ON THE MEMO",
            who,
            "STAGE STOCK FOR",
            job,
            f"Memo for the client {who}.",
            f"Stage stock for {job}.",
            "Please stage the lines below. Nothing is extended.",
            block,
            "SECOND MEMO",
            "Payroll desk",
            f"Carpenter time for that same job runs {h} hours.",
            f"Use {r} dollars an hour from the crew card.",
            f"Prepare the cost estimate with {pct} on materials and labor together.",
            "Do not add a delivery charge.",
        ]
    elif layout == 8:
        body = [
            "SITE WALK NOTES",
            f"Walk {code}",
            f"Town {place}",
            "WALKED FOR",
            who,
            "CARPENTRY WALKED",
            job,
            f"Walked for the client {who}.",
            f"The walk covers {job}.",
            "The notes below are the bid backup.",
            block,
            f"The walk set the crew at {h} hours, with pay running {r} dollars an hour.",
            f"Bid instructions in the client file include {pct} on materials and labor together.",
            "Prepare the cost estimate for the client. The accountant quotes sales tax outside this backup.",
        ]
    else:
        body = [
            "FACILITIES LOG",
            f"Log {code}",
            f"Town {place}",
            "EMPLOYER ON THE LOG",
            who,
            "WORK REQUESTED",
            job,
            f"Log for the employer {who}.",
            f"Work requested is {job}.",
            f"In-house rule for estimates puts {pct} on materials and labor together.",
            f"Lead carpenter booked {h} hours and the burdened figure runs {r} dollars an hour.",
            block,
            "Prepare the cost estimate for the employer from this log. No extensions are written here.",
        ]
    return "\n".join(body)


def make_row(seed, index, attempt):
    layout = index % 10
    draw = Draw(seed, index * 1000 + attempt * 80)
    code = "".join(draw.pick(LETTERS) for _ in range(4))
    chosen = []
    place = take_string(draw, PLACES, chosen)
    if place is None:
        return None
    chosen.append(place)
    party_pool = EMPLOYERS if layout % 2 else CLIENTS
    who = take_string(draw, party_pool, chosen)
    if who is None:
        return None
    chosen.append(who)
    job = take_string(draw, JOBS, chosen)
    if job is None:
        return None
    chosen.append(job)
    count = COUNTS[layout]
    items = []
    spins = 0
    while len(items) < count and spins < len(ITEMS) * 3:
        spins += 1
        item = draw.pick(ITEMS)
        if conflicts(item, chosen + items):
            continue
        items.append(item)
    if len(items) < count:
        return None
    used = set()
    qtys = []
    costs = []
    for mat_index in range(count):
        if layout == 4 and mat_index == 0:
            qty = take_num(draw, BIG_QTYS, used)
        elif layout == 9:
            qty = take_num(draw, EDGE_QTY, used)
        else:
            qty = take_num(draw, QTYS, used)
        if layout == 9:
            cost = take_num(draw, EDGE_COST, used)
        else:
            cost = take_num(draw, COSTS, used)
        if qty is None or cost is None:
            return None
        qtys.append(canon(qty))
        costs.append(canon(cost))
    if layout == 9:
        hours = take_num(draw, EDGE_HOURS, used)
        rate = take_num(draw, EDGE_RATES, used)
        markup = 0
        if numkey(markup) in used:
            return None
    else:
        hours = take_num(draw, HOURS, used)
        rate = take_num(draw, RATES, used)
        markup = take_num(draw, MARKUPS, used)
    if hours is None or rate is None or markup is None:
        return None
    hours, rate, markup = canon(hours), canon(rate), canon(markup)
    materials = []
    lines = []
    for item, qty, cost in zip(items, qtys, costs):
        materials.append({"item": item, "quantity": qty, "unit_cost": cost})
        lines.append(material_line(layout, item, qty, cost))
    pct = show_pct(markup, layout % 2 == 1)
    text = render(layout, who, job, lines, hours, rate, pct, code, place)
    if any(part not in text for part in (who, job, pct, show(hours, "plain"), show(rate, "plain"), *lines)):
        return None
    if not bounded(text, who) or not bounded(text, job) or any(not bounded(text, item) for item in items):
        return None
    if not bounded(text, pct) or not bounded(text, show(hours, "plain")) or not bounded(text, show(rate, "plain")):
        return None
    facts = {
        "client": who,
        "job": job,
        "materials": materials,
        "labor_hours": hours,
        "labor_rate": rate,
        "markup_percent": markup,
    }
    return {
        "id": f"v-1305-{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def build_rows(seed, per_task):
    rows = []
    seen = set()
    for index in range(per_task):
        made = None
        for attempt in range(40):
            row = make_row(seed, index, attempt)
            if row is None:
                continue
            key = " ".join(row["input"].lower().split())
            if key in seen:
                continue
            seen.add(key)
            made = row
            break
        if made is None:
            raise RuntimeError("could not build a unique row")
        rows.append(made)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
