import argparse
import hashlib
import json


def draw(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def pick(seed, n, mod):
    return int.from_bytes(draw(seed, n)[:8], "big") % mod


def permute(seed, salt, items):
    keyed = [(draw(seed, f"{salt}-{i}"), i, item) for i, item in enumerate(items)]
    keyed.sort()
    return [item for _, _, item in keyed]


def clean_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("bad number")
    if isinstance(value, int):
        return value
    scaled = round(value * 4)
    whole, rem = divmod(int(scaled), 4)
    if rem == 0:
        return whole
    return whole + (0.25, 0.5, 0.75)[rem - 1]


def from_quarters(q):
    whole, rem = divmod(int(q), 4)
    if rem == 0:
        return whole
    return whole + (0.25, 0.5, 0.75)[rem - 1]


def num_text(value):
    value = clean_number(value)
    if isinstance(value, int):
        return str(value)
    scaled = round(value * 4)
    whole, rem = divmod(int(scaled), 4)
    return str(whole) + (".25", ".5", ".75")[rem - 1]


def grouped(text):
    if "." in text:
        head, frac = text.split(".", 1)
        frac = "." + frac
    else:
        head, frac = text, ""
    if len(head) <= 3:
        return head + frac
    pieces = []
    while len(head) > 3:
        pieces.append(head[-3:])
        head = head[:-3]
    pieces.append(head)
    pieces.reverse()
    return ",".join(pieces) + frac


def price_text(value, commas):
    text = num_text(value)
    if commas:
        text = grouped(text)
    return "$" + text


def avoid(value, banned, whole):
    step = 1 if whole else 0.25
    for _ in range(80):
        value = clean_number(value)
        if not whole and isinstance(value, int):
            value = clean_number(value + 0.25)
            continue
        if whole and not isinstance(value, int):
            value = int(round(value))
        if not any(value == item for item in banned):
            return value
        value = value + step
    return clean_number(value)


def choose_from(seed, n, options, banned):
    start = pick(seed, n, len(options))
    for k in range(len(options)):
        value = clean_number(options[(start + k) % len(options)])
        if not any(value == item for item in banned):
            return value
    return clean_number(options[start])


def choose_price(seed, n, low, high, mode, banned):
    if mode == "whole":
        value = low + pick(seed, n, high - low + 1)
        return avoid(value, banned, True)
    low_q = low * 4
    high_q = high * 4
    q = low_q + pick(seed, n, high_q - low_q + 1)
    if mode == "three_quarter":
        q = (q // 4) * 4 + 3
        if q > high_q:
            q -= 4
        if q < low_q:
            q += 4
    elif mode == "fraction" and q % 4 == 0:
        q = q + 1 if q + 1 <= high_q else q - 1
    return avoid(from_quarters(q), banned, False)


MODELS = [
    ("Northline Wanderer 24", 24),
    ("Harborlite Summit 31", 31),
    ("Redmesa Creekline 27", 27),
    ("Fieldstone Baycamp 22", 22),
    ("Cinderpeak Ridgehome 33", 33),
    ("Lakerim Dunecrest 19", 19),
    ("Ironwood Cedarline 26", 26),
    ("Pebbleford Ferryhouse 29", 29),
    ("Sandbar Mesatop 21", 21),
    ("Copperglen Brookside 35", 35),
]

PARTS = [
    ("Fresh water pump", "FW-2201-C"),
    ("Black tank valve", "BV-7740-K"),
    ("Roof sealant tube", "RS-3318-M"),
    ("Converter board", "CB-9055-A"),
    ("Slide motor", "SM-1488-R"),
    ("Thermostat sensor", "TS-6621-D"),
    ("Awning fabric panel", "AF-5104-H"),
    ("Propane regulator", "LP-2876-E"),
    ("Furnace sail switch", "FS-8433-N"),
    ("Toilet flush seal", "TB-1290-P"),
    ("Shore cord end", "SC-4567-J"),
    ("Window crank gear", "WC-3902-L"),
    ("Brake magnet", "BM-6715-T"),
    ("Anode rod", "AR-8044-G"),
    ("Fan blade kit", "FF-2589-S"),
    ("Gasket kit", "GK-7126-Q"),
]

ACTIONS = [
    "Isolate the coach battery and tag the negative cable",
    "Drain the fresh tank into a tub and cap the inlet",
    "Unbolt the failed part and bag the hardware",
    "Set the replacement in place and start the fasteners by hand",
    "Torque the flange in a cross pattern",
    "Restore power and check for leaks at the joints",
    "Support the slide room with stands before the motor comes off",
    "Mark each wire with tape before the connector is opened",
    "Align the new motor shaft with the coupler",
    "Cycle the room out and back while listening for a bind",
    "Shut off the propane supply at the tank",
    "Drop the furnace cover and vacuum the burner area",
    "Seat the new sail switch and reconnect the two leads",
    "Verify burner ignition through the sight glass",
    "Cut back the corroded cord end and strip the conductors",
    "Crimp the replacement end and tug-test each conductor",
    "Plug into a pedestal and confirm polarity",
    "Stretch the new awning fabric and center it on the roller",
    "Set the roller tension and lock the arms",
    "Coat the roof seam and tool the bead smooth",
]

SHOPS = [
    "Red Barn Coachworks",
    "Cinder Lot Service",
    "Two Pines RV",
    "Harbor Bench Repair",
    "Mesa Gate Service",
    "Oak Counter Coach",
    "Lantern Bay RV",
    "Field Mouse Service",
    "Copper Kettle Coachworks",
    "Little Fork RV",
]

COMPLAINTS = [
    "The fresh fixtures spit air and the pump chatters when a tap is opened.",
    "The holding-tank handle will not stay shut and the bay smells.",
    "A roof seam is weeping after the last hard rain.",
    "Cabin lights dim when the converter fan starts.",
    "The slide room groans and stops halfway out.",
    "The furnace fan spins but the burner never lights.",
    "The awning sags and will not lock in the travel position.",
    "A fuel smell shows near the tank valve when it is opened.",
    "The cord end is scorched and the pedestal breaker trips.",
    "The toilet weeps around the bowl when the pedal is pressed.",
]

RATES = [75, 85, 90, 95, 105, 110, 120, 125, 135, 145, 155, 160]

LEAVES = [
    "alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel",
    "india", "juliet", "kilo", "lima", "mike", "november", "oscar", "papa",
    "quebec", "romeo", "sierra", "tango", "uniform", "victor", "whiskey",
    "xray", "yankee", "zulu",
]

PROFILES = [
    {"qty": [[1]], "hours": [1, 2, 4, 8], "price": (40, 220, "whole"), "tax": (0, False), "steps": (21, 2), "commas": False},
    {"qty": [[1, 2, 8, 9], [2, 1, 9, 8], [8, 1, 2, 9], [9, 2, 1, 8]], "hours": [1.25, 2.5, 3.75, 6.25], "price": (36, 380, "any"), "tax": (7.25, True), "steps": (31, 5), "commas": False},
    {"qty": [[6, 1], [1, 6], [8, 2]], "hours": [0.5, 1.5, 2.5], "price": (18, 160, "any"), "tax": (8.5, False), "steps": (41, 3), "commas": False},
    {"qty": [[2, 1, 4], [4, 2, 1], [1, 4, 2]], "hours": [10.25, 11.5, 12.75], "price": (1100, 2400, "any"), "tax": (4, True), "steps": (51, 4), "commas": True},
    {"qty": [[8, 2], [2, 8]], "hours": [1, 3, 5], "price": (50, 300, "whole"), "tax": (6, False), "steps": (61, 2), "commas": False},
    {"qty": [[1, 3, 9], [3, 1, 9], [9, 1, 3]], "hours": [2.25, 2.75, 4.5], "price": (28, 240, "any"), "tax": (9.75, True), "steps": (71, 4), "commas": False},
    {"qty": [[3], [9], [2]], "hours": [7, 8, 9], "price": (40, 200, "three_quarter"), "tax": (5, False), "steps": (81, 3), "commas": False},
    {"qty": [[1, 2, 1, 8], [2, 1, 8, 2], [8, 1, 2, 1]], "hours": [1.25, 1.75, 3.25], "price": (36, 260, "any"), "tax": (6.5, True), "steps": (91, 5), "commas": False},
    {"qty": [[4, 4], [4, 9], [9, 4]], "hours": [5.5, 6.5, 7.5], "price": (45, 190, "any"), "tax": (0, True), "steps": (101, 2), "commas": False},
    {"qty": [[2, 1, 2], [1, 2, 1], [2, 2, 1]], "hours": [0.25, 0.75, 1.75], "price": (4, 17, "fraction"), "tax": (10.5, False), "steps": (111, 4), "commas": False},
]

ASKS = [
    "Work order for the tech: list the parts needed, estimate costs, and plan work procedures from the parts list and the technical manual.",
    "Shop ticket for the tech: list the parts needed, estimate costs, and plan work procedures from the diagram and the vendor invoice.",
    "Service note: list parts needed, estimate costs, and plan work procedures, using the technical manual and the parts list below.",
    "Flat-rate assignment: list the parts needed, estimate costs, and plan the work procedures copied in the technical manual clip.",
    "Warranty assignment: list parts needed, estimate costs, and plan work procedures using the parts schedule and the diagram note.",
    "Export assignment: list the parts needed, estimate costs, and plan work procedures from this parts list and the manual block.",
    "Traveler assignment: list parts needed, estimate costs, and plan work procedures from the diagram sketch and the bin list.",
    "Estimate assignment: list the parts needed, estimate costs, and plan work procedures using the parts list, the technical manual, and the diagram note.",
    "Counter assignment: list the parts needed, estimate costs, and plan work procedures from the parts requisition and the manual photocopy.",
    "Board assignment: list parts needed, estimate costs, and plan work procedures from the diagram on the board and the chalked parts.",
]

MESS = [
    "Writer scratched out a guess about a bad breaker; ignore that guess and use this packet.",
    "The invoice was stapled crooked; read the printed lines and skip the staple scribble.",
    "Owner is in the lounge and will approve extra only if we call first.",
    "Flat-rate book was open to the wrong coach series; this clip is the one that matches.",
    "Adjuster asked for photos of the old part before it is tossed.",
    "Export includes a blank trailer row from the software; there is no trailer row in this copy.",
    "Traveler got rained on; the ink is intact and the sketch is still the source.",
    "Customer copy stays at the counter; this file is the shop copy.",
    "Counter clerk underlined the catalog numbers in pencil; the printed numbers govern.",
    "Night tech erased an older sketch; the remaining chalk is the procedure to plan.",
]


def leaf_for(index):
    if index < len(LEAVES):
        return LEAVES[index]
    return LEAVES[index % len(LEAVES)] + " " + LEAVES[(index // len(LEAVES)) - 1]


def block_parts(parts, style, commas):
    lines = []
    for p in parts:
        name = p["part_name"]
        number = p["part_number"]
        qty = num_text(p["quantity"])
        price = price_text(p["unit_price"], commas)
        if style == 0:
            lines.append(f"{name} | {number} | pull {qty} | each {price}")
        elif style == 1:
            lines.append(f"{number} // {name} // each {price} // pull {qty}")
        elif style == 2:
            lines.append(f"Pull {qty} of {name}, catalog {number}, each {price}")
        elif style == 3:
            lines.append(f"each {price} :: pull {qty} :: {number} :: {name}")
        elif style == 4:
            lines.append(f"{name}    catalog {number}    bin pull {qty}    each {price}")
        elif style == 5:
            lines.append(f"part {name} // catalog {number} // pull {qty} // each {price}")
        elif style == 6:
            lines.append(f"Bin {name} ({number}) pull {qty}, each {price}")
        elif style == 7:
            lines.append(f"{qty} units of {name} under catalog {number} at each {price}")
        elif style == 8:
            lines.append(f"Req {number} | {name} | qty {qty} | each {price}")
        else:
            lines.append(f"{price} each for {name} number {number}, pull {qty}")
    return "\n".join(lines)


def block_steps(steps, style):
    lines = []
    for s in steps:
        n = num_text(s["step_no"])
        action = s["action"]
        if style == 0:
            lines.append(f"Manual line {n}. {action}")
        elif style == 1:
            lines.append(f"Balloon {n} on the diagram: {action}")
        elif style == 2:
            lines.append(f"Page note {n} - {action}")
        elif style == 3:
            lines.append(f"{n}) {action}")
        elif style == 4:
            lines.append(f"Callout {n}: {action}")
        elif style == 5:
            lines.append(f"procedure {n} | {action}")
        elif style == 6:
            lines.append(f"Sketch mark {n} means {action}")
        elif style == 7:
            lines.append(f"In order {n}, {action}")
        elif style == 8:
            lines.append(f"Photocopy item {n}. {action}")
        else:
            lines.append(f"Board item {n} - {action}")
    return "\n".join(lines)


def money_block(style, hours, rate, tax_text):
    h = num_text(hours)
    r = price_text(rate, False)
    blocks = [
        [
            f"Hard card clocks {h} hours for this visit, and the leak check is included.",
            f"Bay card shows {r} an hour this week for the coach bays and the mobile truck.",
            f"Material stamp {tax_text} beside the register, and the clock is excluded.",
        ],
        [
            f"Pencil time sheet says {h} hours, road test included, cleanup included.",
            f"Summer board shows {r} an hour for bay work after the adjustment.",
            f"Invoice tax imprint {tax_text} on material only, never on the clock.",
        ],
        [
            f"Writer booked {h} hours, including cleanup and the leak check.",
            f"Shop card in the cage shows {r} an hour for coach work this week.",
            f"The material imprint reads {tax_text}, posted above the register.",
        ],
        [
            f"Grid time for the operation is {h} hours, leak check included.",
            f"The cage card shows {r} an hour for this week on coach jobs.",
            f"Clip stamp {tax_text} applies to material and skips labor time.",
        ],
        [
            f"Authorized time on the file is {h} hours, including the water test.",
            f"File card shows {r} an hour for warranty bay work this month.",
            f"Material imprint on the file reads {tax_text} for parts only.",
        ],
        [
            f"Quoted clock {h} hours sits on each data line, leak check included.",
            f"Pay figure {r} an hour sits on each data line for this week.",
            f"Material imprint {tax_text} sits on each data line and skips the clock.",
        ],
        [
            f"Chalked time {h} hours, and the water test is already inside that figure.",
            f"Stall board shows {r} an hour for the week of this visit.",
            f"Material chalk {tax_text} in the corner, clock not included.",
        ],
        [
            f"Estimate clock, leak check included, reads {h} hours.",
            f"The counter card shows {r} an hour for coach work this week.",
            f"Material notice reads {tax_text} and does not touch the clock.",
        ],
        [
            f"Counter clock {h} hours, panel time and leak check included.",
            f"Posted card shows {r} an hour beside the parts window.",
            f"Rubber stamp {tax_text} on material, clock excluded.",
        ],
        [
            f"Corner chalk {h} hours, water test included, no road test.",
            f"Top of the board shows {r} an hour for this week.",
            f"Side chalk {tax_text} for material, and the clock is plain.",
        ],
    ]
    return "\n".join(blocks[style])


def data_rows(ctx):
    h = num_text(ctx["hours"])
    r = price_text(ctx["rate"], False)
    tax = ctx["tax_text"]
    lines = []
    for p in ctx["parts"]:
        lines.append(
            "coach "
            + ctx["vehicle"]
            + " // part "
            + p["part_name"]
            + " // catalog "
            + p["part_number"]
            + " // pull "
            + num_text(p["quantity"])
            + " // each "
            + price_text(p["unit_price"], ctx["commas"])
            + " // clock "
            + h
            + " // pay "
            + r
            + " // stamp "
            + tax
        )
    return "\n".join(lines)


def document(style, ctx):
    parts = block_parts(ctx["parts"], style, ctx["commas"])
    steps = block_steps(ctx["steps"], style)
    money = money_block(style, ctx["hours"], ctx["rate"], ctx["tax_text"])
    v = ctx["vehicle"]
    shop = ctx["shop"]
    ticket = ctx["ticket"]
    complaint = ctx["complaint"]
    leaf = ctx["leaf"]
    ask = ASKS[style]
    mess = MESS[style]
    if style == 0:
        body = [
            shop,
            f"Internal copy {leaf}",
            f"Packet {ticket}",
            ask,
            f"Complaint on the tag: {complaint}",
            f"Coach on the file: {v}",
            "PARTS LIST",
            parts,
            "TECHNICAL MANUAL EXCERPT",
            steps,
            money,
            mess,
        ]
    elif style == 1:
        body = [
            shop,
            f"Internal copy {leaf}",
            ask,
            "DIAGRAM CALLOUTS",
            steps,
            f"Complaint written on the invoice: {complaint}",
            f"Coach named on the invoice: {v}",
            "VENDOR INVOICE LINES",
            parts,
            money,
            f"Invoice {ticket}",
            mess,
        ]
    elif style == 2:
        body = [
            f"To the tech at {shop}",
            f"Internal copy {leaf}",
            f"About packet {ticket}",
            ask,
            f"Coach: {v}",
            f"Complaint: {complaint}",
            "From the technical manual:",
            steps,
            "From the parts list:",
            parts,
            money,
            mess,
        ]
    elif style == 3:
        body = [
            ask,
            "FLAT RATE TECHNICAL MANUAL",
            steps,
            f"Coach the clip applies to: {v}",
            money,
            "Catalog lines that form the parts list:",
            parts,
            shop,
            f"Internal copy {leaf}",
            f"Clip {ticket}",
            f"Complaint the writer heard: {complaint}",
            mess,
        ]
    elif style == 4:
        body = [
            shop,
            "WARRANTY FILE",
            f"File {ticket}",
            f"Internal copy {leaf}",
            ask,
            f"Coach covered by the file: {v}",
            "PARTS SCHEDULE",
            parts,
            money,
            "DIAGRAM NOTE",
            steps,
            f"Owner complaint: {complaint}",
            mess,
        ]
    elif style == 5:
        body = [
            ask,
            "CODEBOOK",
            "This export is one parts-list row per line, denormalized so each line repeats the coach, the clock, the pay figure, and the material stamp.",
            "coach is the make and model from the work order header.",
            "part is the catalog name.",
            "catalog is the printed catalog number.",
            "pull is how many units leave the bin.",
            "each is the dollars for one unit.",
            "clock is the quoted hours for the whole job, repeated on every line.",
            "pay is the dollars per hour from the cage card, repeated on every line.",
            "stamp is the material percent imprint, repeated on every line.",
            "The manual block under the data is the procedure to plan, in order.",
            "DATA",
            data_rows(ctx),
            "MANUAL BLOCK",
            steps,
            money,
            shop,
            f"Internal copy {leaf}",
            f"Export id {ticket}",
            f"Complaint carried in the header note: {complaint}",
            mess,
        ]
    elif style == 6:
        body = [
            "TRAVELER",
            shop,
            f"Internal copy {leaf}",
            ask,
            "DIAGRAM SKETCH",
            steps,
            f"Coach on the traveler: {v}",
            f"Tag complaint: {complaint}",
            "BIN LIST",
            parts,
            money,
            f"Traveler {ticket}",
            mess,
        ]
    elif style == 7:
        body = [
            f"{shop} estimate packet",
            f"Internal copy {leaf}",
            f"File {ticket}",
            ask,
            f"The coach is {v}, and it has been in the stall since morning.",
            f"What the owner said: {complaint}",
            "Parts list attached from the catalog:",
            parts,
            "Technical manual sequence to plan from:",
            steps,
            "Diagram note in the margin uses the same order numbers as the manual sequence above.",
            money,
            mess,
        ]
    elif style == 8:
        body = [
            shop,
            "PARTS REQUISITION",
            parts,
            f"Coach the requisition names: {v}",
            "STAMP AND CLOCK",
            money,
            "MANUAL PHOTOCOPY",
            steps,
            ask,
            f"Internal copy {leaf}",
            f"Requisition {ticket}",
            f"Counter note of the complaint: {complaint}",
            mess,
        ]
    else:
        body = [
            "WHITEBOARD",
            mess,
            shop,
            money,
            "CHALKED PARTS",
            parts,
            f"Coach chalked at the top: {v}",
            f"Complaint chalked under the coach: {complaint}",
            "DIAGRAM ON THE BOARD",
            steps,
            ask,
            f"Internal copy {leaf}",
            f"Board {ticket}",
        ]
    return "\n".join(body)


def build_row(seed, index, vehicles, shops, complaints, layouts):
    vehicle, model_num = vehicles[index % len(vehicles)]
    profile = PROFILES[index % len(PROFILES)]
    banned = [model_num]
    qty = profile["qty"][pick(seed, f"qty-{index}", len(profile["qty"]))]
    banned.extend(qty)
    start_no, nsteps = profile["steps"]
    step_nos = list(range(start_no, start_no + nsteps))
    banned.extend(step_nos)
    hours = choose_from(seed, f"hours-{index}", profile["hours"], banned)
    banned.append(hours)
    tax_value, tax_word = profile["tax"]
    tax_value = clean_number(tax_value)
    banned.append(tax_value)
    rate = choose_from(seed, f"rate-{index}", RATES, banned)
    banned.append(rate)
    low, high, mode = profile["price"]
    pool = permute(seed, f"parts-{index}", PARTS)
    parts = []
    for k, q in enumerate(qty):
        name, number = pool[k]
        price = choose_price(seed, f"price-{index}-{k}", low, high, mode, banned)
        banned.append(price)
        parts.append({
            "part_name": name,
            "part_number": number,
            "quantity": int(q),
            "unit_price": price,
        })
    act_start = pick(seed, f"act-{index}", len(ACTIONS))
    steps = []
    for j, step_no in enumerate(step_nos):
        steps.append({
            "step_no": int(step_no),
            "action": ACTIONS[(act_start + j) % len(ACTIONS)],
        })
    facts = {
        "vehicle_model": vehicle,
        "parts": parts,
        "labor_hours": hours,
        "labor_rate": rate,
        "tax_rate": tax_value,
        "procedure_steps": steps,
    }
    ctx = {
        "vehicle": vehicle,
        "parts": parts,
        "hours": hours,
        "rate": rate,
        "tax_text": num_text(tax_value) + (" percent" if tax_word else "%"),
        "steps": steps,
        "ticket": str(100000 + pick(seed, f"ticket-{index}", 900000)),
        "shop": shops[index % len(shops)],
        "complaint": complaints[index % len(complaints)],
        "leaf": leaf_for(index),
        "commas": profile["commas"],
    }
    text = document(layouts[index % len(layouts)], ctx)
    ident = "v-t1316-" + f"{index:02d}-" + draw(seed, f"id-{index}").hex()[:6]
    return {"id": ident, "sample_no": 1316, "input": text, "facts": facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    seed = args.seed
    vehicles = permute(seed, "vehicles", MODELS)
    shops = permute(seed, "shops", SHOPS)
    complaints = permute(seed, "complaints", COMPLAINTS)
    layouts = permute(seed, "layout", list(range(10)))
    for index in range(args.per_task):
        print(json.dumps(build_row(seed, index, vehicles, shops, complaints, layouts), ensure_ascii=True))


if __name__ == "__main__":
    main()
