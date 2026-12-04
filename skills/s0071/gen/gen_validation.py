#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys


def draw(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, "big")


def num_key(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, float):
        return format(value, "f").rstrip("0").rstrip(".")
    return str(int(value))


def fmt_num(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, float):
        return format(value, "f").rstrip("0").rstrip(".")
    sign = "-" if value < 0 else ""
    number = abs(int(value))
    if number >= 1000:
        return sign + f"{number:,}"
    return sign + str(number)


def reserve(value, used):
    key = num_key(value)
    if key in used:
        raise RuntimeError("pin collision " + key)
    used.add(key)
    return value


def choose(seed, token, options, used):
    start = draw(seed, token) % len(options)
    for step in range(len(options)):
        value = options[(start + step) % len(options)]
        key = num_key(value)
        if key not in used:
            used.add(key)
            return value
    base = 400 + draw(seed, token + "-more") % 4000
    step = 0
    while True:
        value = base + step
        key = num_key(value)
        if key not in used:
            used.add(key)
            return value
        step += 1


def work_order(seed, token, used):
    start = draw(seed, token) % 9000
    for step in range(9000):
        number = 1000 + (start + step) % 9000
        key = num_key(number)
        if key not in used:
            used.add(key)
            return "WO-" + str(number)
    raise RuntimeError("work order exhausted")


SITES = [
    "Cedar Ridge Wind Farm",
    "Hollow Creek Wind Farm",
    "Red Bluff Wind Project",
    "Prairie Switch Wind Farm",
    "Iron Valley Wind Project",
    "Kettle River Wind Farm",
    "Fox Run Wind Project",
    "High Lonesome Wind Farm",
    "Split Rock Wind Project",
    "Open Range Wind Farm",
    "Clearwater Flats Wind Farm",
    "Grey Owl Wind Farm",
    "Sand Hill Wind Project",
    "Cold Spring Wind Farm",
    "East Bench Wind Project",
    "Lonesome Pine Wind Project",
    "Table Rock Wind Farm",
    "Dry Coulee Wind Farm",
    "Bright Mesa Wind Project",
    "Stone Fence Wind Farm",
]

MONTHS = [
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
]

SUPPLIERS = [
    "Northline Parts",
    "Harbor Bolt Supply",
    "Fieldwire Bearings",
    "Plainview Fasteners",
    "Redoak Lubricants",
    "Kiln Road Metals",
    "Lowell Gear Exchange",
    "Marlow Hose and Fitting",
    "Benton Seal Company",
    "Orchard City Electric",
]

CUES = {
    "preventive_maintenance": [
        "preventive maintenance",
        "scheduled service",
        "planned inspection",
        "PM",
    ],
    "repair": ["repair", "corrective", "unplanned fault"],
    "operations": [
        "operations",
        "site monitoring",
        "site support",
        "routine running cost",
    ],
}

ASSETS = {
    "preventive_maintenance": ["blade wash", "grease round", "torque check", "filter swap"],
    "repair": ["gearbox leak", "yaw motor", "pitch drive", "converter trip"],
    "operations": ["night dispatch", "pad checks", "string walks", "substation rounds"],
}

PATTERNS = [
    ["preventive_maintenance", "repair", "operations"],
    ["repair", "operations", "preventive_maintenance"],
    ["preventive_maintenance", "repair", "operations", "repair"],
    ["operations", "preventive_maintenance", "repair"],
    ["preventive_maintenance", "repair", "operations"],
    ["repair", "preventive_maintenance", "operations", "preventive_maintenance"],
    ["preventive_maintenance", "preventive_maintenance", "repair", "operations"],
    ["operations", "repair", "preventive_maintenance"],
    ["repair", "preventive_maintenance", "operations", "repair", "operations"],
    ["preventive_maintenance", "operations", "repair", "operations"],
]

SHIFTS = [0, 1, 2, 3, 1, 2, 3, 2, 1, 0]

INT_RATES = [72, 75, 78, 80, 84, 85, 90, 96, 98, 102, 108, 114, 120, 132]
DEC_RATES = [88.5, 92.5, 97.25, 104.75, 110.5, 118.25, 125.75, 131.5]
PCT_POOL = [5, 8, 10, 12, 15, 18, 20, 25]

UNITS = {
    "preventive_maintenance": [6, 8, 9, 11, 12, 14, 16, 18, 21, 22, 24, 28],
    "repair": [1, 2, 3, 4, 5, 6],
    "operations": [1, 2, 3],
}
HOURS = {
    "preventive_maintenance": [0.5, 1.25, 1.5, 2, 2.25, 2.5, 2.75, 3, 3.5, 4, 4.5, 5, 6.25],
    "repair": [6.5, 7.5, 8.5, 9.5, 11.5, 13, 14, 16, 18, 22],
    "operations": [8, 10, 16, 20, 24, 28, 32, 36, 40],
}
PARTS = {
    "preventive_maintenance": [0, 35, 45, 60, 75, 90, 110, 135, 160, 210, 240, 275],
    "repair": [640, 780, 960, 1280, 1540, 1760, 2125, 2480, 3120, 4680, 6240, 8375],
    "operations": [0, 55, 85, 130, 190, 260, 340, 480, 720, 890],
}

INTROS = [
    "WORK ORDER PACKET\nPlant on the paperwork: {site}.\nWindow covered: the {month} outage.\nThe maintenance lead left these orders for a cost build. Extend technician time, turbine or job counts and supplier invoices. The total line on the cover was left blank.",
    "To the plant controller\nSubject: cost build for {site}\nThis note covers the {month} window. I pulled the open orders and need them priced before the review. The lines below are source documents, and I have not rolled them up.",
    "LABOR PLAN AND SUPPLIER REGISTER\nPlant: {site}\nPlanning month: {month}.\nLabor planning sat with purchasing. Hours and counts are on the plan, and supplier bills are attached to each order. Join them by work order when you extend the estimate.",
    "SHIFT HANDOVER\nSite named on the board: {site}\nHandover month: {month}.\nOutgoing crew notes for the cost build. Price what became an order and ignore chatter that never did. The rollup line in the log is empty.",
    "PURCHASING REGISTER\n{site}\nBuyer export for the {month} window.\nPurchasing listed supplier bills beside the planner hours and the number of turbines or jobs. Finance still has to extend them.",
    "CONTRACTOR SCHEDULE\nSchedule for {site} during {month}.\nThe contractor sent the visit plan and our buyer matched each supplier bill to an order. Use both parts when you price the schedule. Nobody has written a rollup yet.",
    "QUARTERLY MEMORANDUM\nPlant: {site}\nQuarter mark: {month}.\nThis memorandum collects the open orders for the quarterly cost build. The figures sit on the orders and the bills. The answer line at the bottom is blank.",
    "INVOICE BUNDLE\nBundle for {site}\nInvoices for the {month} window arrived first, and the labor notes are clipped to each one. Read the bill and the hours together before you estimate. The cover total is blank.",
    "CREW PACKET\nBoard heading: {site}\nOutage month: {month}.\nThe foreman marked every order and left the pricing to finance. Hours, counts and supplier bills are the only figures that should enter the estimate.",
    "APPROPRIATION REQUEST\nRequesting plant: {site}\nSeason: {month}.\nThe board asked for an estimate built from the orders below. Hours, the number of turbines or jobs, and supplier bills are attached. The appropriation line itself is unfilled.",
]

RATES = [
    "Field technicians bill {rate} an hour on every order in this packet.",
    "Our crew bills {rate} an hour for technician time on these orders.",
    "Technician time on these orders is billed at {rate} an hour.",
    "Pay the technicians {rate} an hour while they work these orders.",
    "Use {rate} an hour when you price technician time in this packet.",
    "Technician time prices at {rate} an hour across the orders below.",
    "Every technician hour in this packet is priced at {rate} while the orders are open.",
    "Bill {rate} an hour for technicians before you extend any order.",
    "Technician time runs {rate} an hour on the lines in this packet.",
    "Price every technician hour at {rate} as you build the estimate.",
]

PCTS = [
    "Add {pct} to labor and materials on each line marked repair, and add nothing on the other lines.",
    "This packet carries {pct} extra on labor and materials when the line is marked repair, and the other lines stay straight.",
    "Use {pct} as the adder on labor and materials for a line marked repair, and skip that adder on every other line.",
    "Finance set {pct} as the only adder, and it applies to labor and materials on a line marked repair.",
    "After labor and materials are extended, tack on {pct} for a line marked repair and tack on nothing for the rest.",
    "A line marked repair takes {pct} on top of labor and materials, and any other line does not.",
    "Put {pct} on labor and materials for a line marked repair, and keep that adder off the remaining lines.",
    "Only a line marked repair picks up {pct} on labor and materials in this packet.",
    "Extend labor and materials, then apply {pct} solely where the line is marked repair.",
    "The adder is {pct} on labor and materials, and it is limited to a line marked repair.",
]

SNAGS = [
    "The north crane stays parked until the gearbox stand shows up, and that delay does not change any line in this packet.",
    "The access road is soft after rain, but the crew still intends to walk every turbine named here.",
    "A substation visitor log for the week is blank and does not add or remove lines.",
    "Radios are spotty on the far pads, so the lead will carry a spare handset.",
    "The yaw locks were checked yesterday and that finding is already folded into the lines below.",
    "Blade washing water is on site in totes and is not a separate line.",
    "Climbing gear was recertified recently and no extra charge is written here.",
    "The control room stays staffed while the pads are walked.",
    "A rented telehandler is already on the pad and its stand-down day is not one of these lines.",
    "Transformer fans are noisy, but no extra work is opened for them in this packet.",
]

CLOSES = [
    "Send the estimated cost for the whole packet once every order is extended.",
    "I need a single estimated figure that rolls up every order in this note.",
    "Join the plan to the register and send the estimated cost.",
    "Price the handover as written and return the estimated cost.",
    "Extend the register and reply with the estimated cost.",
    "Turn the schedule and the invoices into one estimated cost.",
    "Please answer this memorandum with the estimated cost.",
    "After you match invoices to hours, send the estimated cost.",
    "The foreman wants the estimated cost back before the outage starts.",
    "The board packet should carry one estimated cost for the orders above.",
]

ORDERS = [
    ["intro", "rate", "pct", "items", "snag", "close"],
    ["intro", "pct", "items", "rate", "snag", "close"],
    ["intro", "rate", "items", "pct", "close", "snag"],
    ["intro", "snag", "items", "rate", "pct", "close"],
    ["intro", "items", "rate", "pct", "snag", "close"],
    ["intro", "pct", "rate", "items", "close", "snag"],
    ["intro", "items", "snag", "pct", "rate", "close"],
    ["intro", "snag", "rate", "items", "close", "pct"],
    ["intro", "rate", "snag", "items", "pct", "close"],
    ["intro", "items", "pct", "snag", "close", "rate"],
]


def item_block(style, it):
    wo = it["work_order"]
    cue = it["cue"]
    units = it["u"]
    hours = it["h"]
    money = it["money"]
    one = it["one"]
    many = it["many"]
    asset = it["asset"]
    supplier = it["supplier"]
    if style == 0:
        return (
            f"Work order {wo} is the {asset}. "
            f"Marked on the order as {cue}. "
            f"Scope covers {units} {many}. "
            f"Each {one} needs {hours} hours. "
            f"The {supplier} invoice shows {money} for each {one}."
        )
    if style == 1:
        return (
            f"The {supplier} invoice for work order {wo} shows {money} for each {one} on the {asset}. "
            f"Each {one} needs {hours} hours. "
            f"It takes {units} {many}. "
            f"Marked on the order as {cue}."
        )
    if style == 2:
        return (
            f"Plan {hours} hours for each {one} under work order {wo} while the crew handles the {asset}. "
            f"It reaches {units} {many}. "
            f"{supplier} shows {money} for each {one}. "
            f"Marked on the order as {cue}."
        )
    if style == 3:
        return (
            f"Work order {wo} is assigned to {units} {many} for the {asset}. "
            f"The {supplier} invoice shows {money} for each {one}. "
            f"Each {one} needs {hours} hours. "
            f"Marked on the order as {cue}."
        )
    return (
        f"{wo} {asset} {units} {many} {hours} hours for each {one} "
        f"{supplier} invoice {money} for each {one} marked {cue}."
    )


def build_items(seed, index, used):
    layout = index % 10
    pattern = PATTERNS[layout]
    seen = set()
    items = []
    for slot, category in enumerate(pattern):
        first = category not in seen
        seen.add(category)
        units = hours = parts = None
        if layout == 2 and category == "preventive_maintenance" and first:
            parts = reserve(0, used)
        if layout == 3 and category == "preventive_maintenance" and first:
            hours = reserve(0.5, used)
        if layout == 5 and category == "repair" and first:
            units = reserve(1, used)
        if layout == 7 and category == "operations" and first:
            parts = reserve(0, used)
            hours = reserve(40, used)
        if layout == 4 and category == "preventive_maintenance" and first:
            units = choose(seed, f"{index}-{slot}-bigunits", [18, 21, 22, 24, 28], used)
        if layout == 4 and category == "repair" and first:
            parts = choose(seed, f"{index}-{slot}-bigparts", [3120, 4680, 6240, 8375], used)
        if units is None:
            units = choose(seed, f"{index}-{slot}-units", UNITS[category], used)
        if hours is None:
            hours = choose(seed, f"{index}-{slot}-hours", HOURS[category], used)
        if parts is None:
            parts = choose(seed, f"{index}-{slot}-parts", PARTS[category], used)
        one = "job" if category == "operations" else "turbine"
        many = one if units == 1 else one + "s"
        cues = CUES[category]
        cue = cues[(SHIFTS[layout] + slot) % len(cues)]
        assets = ASSETS[category]
        asset = assets[draw(seed, f"{index}-{slot}-asset") % len(assets)]
        supplier = SUPPLIERS[draw(seed, f"{index}-{slot}-supplier") % len(SUPPLIERS)]
        items.append({
            "work_order": work_order(seed, f"{index}-{slot}-wo", used),
            "category": category,
            "units": units,
            "hours_per_unit": hours,
            "parts_per_unit": parts,
            "cue": cue,
            "asset": asset,
            "supplier": supplier,
            "one": one,
            "many": many,
            "u": fmt_num(units),
            "h": fmt_num(hours),
            "money": "$" + fmt_num(parts),
        })
    return items


def render(layout, site, month, rate_txt, pct_text, blocks):
    sections = {
        "intro": INTROS[layout].format(site=site, month=month),
        "rate": RATES[layout].format(rate=rate_txt),
        "pct": PCTS[layout].format(pct=pct_text),
        "items": "\n\n".join(blocks),
        "snag": SNAGS[layout],
        "close": CLOSES[layout],
    }
    return "\n\n".join(sections[key] for key in ORDERS[layout]).strip()


def build(seed, index):
    layout = index % 10
    used = set()
    if layout == 3:
        pct = reserve(0, used)
    elif layout == 6:
        pct = reserve(7.5, used)
    elif layout == 9:
        pct = reserve(12.5, used)
    else:
        pct = choose(seed, f"{index}-pct", PCT_POOL, used)
    rate_pool = DEC_RATES if layout in (1, 8) else INT_RATES
    rate = choose(seed, f"{index}-rate", rate_pool, used)
    items = build_items(seed, index, used)
    site = SITES[draw(seed, f"{index}-site") % len(SITES)]
    month = MONTHS[draw(seed, f"{index}-month") % len(MONTHS)]
    pct_text = fmt_num(pct) + (" percent" if layout % 2 else "%")
    rate_txt = "$" + fmt_num(rate)
    blocks = [item_block(layout % 5, item) for item in items]
    text = render(layout, site, month, rate_txt, pct_text, blocks)
    facts = {
        "site": site,
        "labor_rate_per_hour": rate,
        "repair_contingency_percent": pct,
        "items": [
            {
                "work_order": item["work_order"],
                "category": item["category"],
                "units": item["units"],
                "hours_per_unit": item["hours_per_unit"],
                "parts_per_unit": item["parts_per_unit"],
            }
            for item in items
        ],
    }
    return {
        "id": f"v-s0071-{index:02d}",
        "sample_no": 71,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for index in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, index), ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
